// One process per configuration. Files are read before and written after timing.
#include <algorithm>
#include <chrono>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
#include <openjpeg-2.5/openjpeg.h>

using Bytes = std::vector<unsigned char>;
namespace fs = std::filesystem;
using std::string;
struct Config {
    bool encode;
    string backend;
    int threads, slots, k, mbps, style, reduce, trials, loops;
#ifdef J2K_FLAT
    int width() const { return 999*k; }
    int height() const { return 540*k; }
#else
    int width() const { return 1024*k; }
    int height() const { return 429*k; }
#endif
    int byte_target=0;
    int budget() const { return byte_target ? byte_target : mbps*1000000/(8*24); }
    int w() const { return (width()+(1<<reduce)-1)>>reduce; }
    int h() const { return (height()+(1<<reduce)-1)>>reduce; }
};
struct Frame { Bytes in, out; };

void require(bool ok, string message) {
    if (!ok) throw std::runtime_error(message);
}

// OpenJPEG's stream API uses callbacks, including seek for marker updates.
struct Memory {
    Bytes &data;
    size_t pos = 0;
    static OPJ_SIZE_T read(void *buf, OPJ_SIZE_T n, void *ptr) {
        auto &m = *static_cast<Memory*>(ptr);
        if (m.pos >= m.data.size()) return OPJ_SIZE_T(-1);
        n = std::min(n, m.data.size()-m.pos);
        memcpy(buf,m.data.data()+m.pos,n);
        m.pos += n;
        return n;
    }
    static OPJ_SIZE_T write(void *buf, OPJ_SIZE_T n, void *ptr) {
        auto &m = *static_cast<Memory*>(ptr);
        if (m.pos+n > m.data.size()) m.data.resize(m.pos+n);
        memcpy(m.data.data()+m.pos,buf,n);
        m.pos += n;
        return n;
    }
    static OPJ_BOOL seek(OPJ_OFF_T offset,void *ptr) {
        if (offset<0) return OPJ_FALSE;
        static_cast<Memory*>(ptr)->pos = offset;
        return OPJ_TRUE;
    }
    static OPJ_OFF_T skip(OPJ_OFF_T n,void *ptr) {
        return seek(OPJ_OFF_T(static_cast<Memory*>(ptr)->pos)+n,ptr) ? n : -1;
    }
};
void openjpeg(const Config &c, Frame &f) {
    auto codec = c.encode ? opj_create_compress(OPJ_CODEC_J2K) : opj_create_decompress(OPJ_CODEC_J2K);
    auto log = [](const char *s, void*){std::cerr << s;};
    opj_set_error_handler(codec,log,nullptr);
    opj_set_warning_handler(codec,log,nullptr);
    Memory mem{c.encode ? f.out : f.in};
    auto stream = opj_stream_default_create(!c.encode);
    opj_stream_set_user_data(stream,&mem,nullptr);
    opj_stream_set_user_data_length(stream,mem.data.size());
    opj_stream_set_read_function(stream,Memory::read);
    opj_stream_set_write_function(stream,Memory::write);
    opj_stream_set_skip_function(stream,Memory::skip);
    opj_stream_set_seek_function(stream,Memory::seek);
    opj_image_t *im = nullptr;
    if (c.encode) {
        f.out.clear();
        opj_image_cmptparm_t components[3]{};
        for (auto &comp : components) {
            comp.dx=comp.dy=1; comp.w=c.width(); comp.h=c.height(); comp.prec=12;
        }
        im=opj_image_create(3,components,OPJ_CLRSPC_UNSPECIFIED);
        im->x1=c.width(); im->y1=c.height();
        auto src = reinterpret_cast<const uint16_t*>(f.in.data());
        for (int i=0;i<c.width()*c.height();++i)
            for (int j=0;j<3;++j) im->comps[j].data[i]=src[i*3+j];
        opj_cparameters_t p;
        opj_set_default_encoder_parameters(&p);
        p.numresolution=c.k==2 ? 6 : 7;
        p.tcp_numlayers=1;
        p.tcp_mct=1;
        p.cp_disto_alloc=1;
        if (c.style<0) {
            p.rsiz=c.k==2 ? OPJ_PROFILE_CINEMA_2K : OPJ_PROFILE_CINEMA_4K;
            p.max_cs_size=c.budget();
            p.tcp_rates[0]=4.5*c.width()*c.height()/c.budget();
            p.max_comp_size=OPJ_CINEMA_24_COMP;
        } else {
            // Generic Part 1 path. Cinema forcibly clears every style bit.
            p.mode=c.style & 63;
            p.irreversible=c.style < 64;
            if (c.mbps) p.tcp_rates[0]=4.5*c.width()*c.height()/c.budget();
        }
        require(opj_setup_encoder(codec,&p,im),"encoder setup");
        require(opj_codec_set_threads(codec,c.threads),"threads");
        require(opj_start_compress(codec,im,stream) && opj_encode(codec,stream) &&
                opj_end_compress(codec,stream),"OpenJPEG encode");
    } else {
        opj_dparameters_t p;
        opj_set_default_decoder_parameters(&p);
        p.cp_reduce=c.reduce;
        require(opj_setup_decoder(codec,&p),"decoder setup");
        require(opj_codec_set_threads(codec,c.threads),"threads");
        require(opj_read_header(stream,codec,&im) && opj_decode(codec,stream,im) &&
                opj_end_decompress(codec,stream),"OpenJPEG decode");
        require(im->numcomps==3,"component count");
        for(int j=0;j<3;++j) {
            auto &component=im->comps[j];
            require(int(component.w)==c.w() && int(component.h)==c.h() &&
                    component.prec==12 && !component.sgnd,"unexpected OpenJPEG dimensions or depth");
        }
        auto dest=reinterpret_cast<uint16_t*>(f.out.data());
        for (int i=0;i<c.w()*c.h();++i)
            for (int j=0;j<3;++j) dest[3*i+j]=im->comps[j].data[i];
    }
    opj_image_destroy(im);
    opj_stream_destroy(stream);
    opj_destroy_codec(codec);
}

#include "other.hpp"

int main(int argc,char **argv) try {
    require(argc==14 || argc==16,"worker enc|dec backend threads slots k mbps style reduce trials loops input output count [--bytes N]");
    Config c{string(argv[1])=="enc",argv[2],std::stoi(argv[3]),std::stoi(argv[4]),std::stoi(argv[5]),
             std::stoi(argv[6]),std::stoi(argv[7]),std::stoi(argv[8]),std::stoi(argv[9]),std::stoi(argv[10])};
    if(argc==16) {
        require(c.backend=="kdu" && c.encode && string(argv[14])=="--bytes","Kakadu encoding only");
        c.byte_target=std::stoi(argv[15]);
        require(c.byte_target>0 && c.byte_target<=1302083,"Invalid byte budget");
    }
    int count=std::stoi(argv[13]);
    require((c.k==2 || c.k==4) && c.reduce>=0 && c.reduce<=2 && count>0 && c.trials>0 &&
            c.loops>0 && c.slots>0 && c.threads>0 && (!c.encode || !c.reduce),"invalid configuration");
    std::vector<Frame> frames(count);
    for (int i=0;i<count;i++) {
        auto path=fs::path(argv[11])/(std::to_string(i)+(c.encode?".xyz":".j2c"));
        auto &f=frames[i];
        f.in.resize(fs::file_size(path));
        require(bool(std::ifstream(path,std::ios::binary).read((char*)f.in.data(),f.in.size())),"input read");
        if (c.encode) require(f.in.size()==size_t(6*c.width()*c.height()),"invalid XYZ size");
        else f.out.resize(6*c.w()*c.h());
    }
    Other other(c);
    auto run=[&](int n){
        if(c.backend=="opj") {
            for(int i=0;i<n;++i) openjpeg(c,frames[i%count]);
        } else other.run(frames,n);
    };
    run(1);
    for (int trial=0;trial<c.trials;++trial) {
        auto start=std::chrono::steady_clock::now();
        run(count*c.loops);
        auto elapsed=std::chrono::steady_clock::now()-start;
        std::cout<<std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count()<<std::endl;
    }
    fs::create_directories(argv[12]);
    for(int i=0;i<count;++i) {
        auto path=fs::path(argv[12])/(std::to_string(i)+(c.encode?".j2c":".xyz"));
        auto &data=frames[i].out;
        require(!data.empty() && bool(std::ofstream(path,std::ios::binary).write((char*)data.data(),data.size())),"output write");
    }
} catch(const std::exception &e) {
    std::cerr<<e.what()<<'\n'; return 1;
} catch(...) { std::cerr<<"codec exception\n"; return 1; }
