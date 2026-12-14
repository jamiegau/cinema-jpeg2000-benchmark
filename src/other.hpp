#include <gail/gail.h>
#include <kdu_elementary.h>
#include <kdu_messaging.h>
#include <kdu_params.h>
#include <kdu_compressed.h>
#include <kdu_sample_processing.h>
#include <kdu_stripe_compressor.h>
#include <kdu_stripe_decompressor.h>

namespace kakadu {
using namespace kdu_supp;

struct Source : kdu_compressed_source {
    Bytes &data;
    size_t pos=0;
    Source(Bytes &b):data(b){}
    int get_capabilities() override { return KDU_SOURCE_CAP_SEQUENTIAL | KDU_SOURCE_CAP_SEEKABLE; }
    kdu_long get_pos() override { return pos; }
    bool seek(kdu_long offset) override {
        if (offset<0 || size_t(offset)>data.size()) return false;
        pos=offset; return true;
    }
    int read(kdu_byte *buf,int n) override {
        n=std::min(n,int(data.size()-pos));
        memcpy(buf,data.data()+pos,n); pos+=n;
        return n;
    }
};
struct Target : kdu_compressed_target {
    Bytes &data;
    size_t pos=0;
    Target(Bytes &b):data(b){data.clear();}
    bool write(const kdu_byte *buf,int n) override {
        if(pos+n>data.size()) data.resize(pos+n);
        memcpy(data.data()+pos,buf,n); pos+=n;
        return true;
    }
    bool start_rewrite(kdu_long back) override {
        if (back<0 || size_t(back)>pos) return false;
        pos-=back; return true;
    }
    bool end_rewrite() override { pos=data.size(); return true; }
};
void process(const Config &c, Frame &f, kdu_thread_env *env) {
    int heights[]={c.h(),c.h(),c.h()}, bits[]={12,12,12}, gaps[]={3,3,3}, offsets[]={0,1,2};
    bool signs[]={false,false,false};
    kdu_codestream cs;
    if(c.encode) {
        Target target(f.out);
        siz_params siz;
        siz.set(Scomponents,0,0,3);
        siz.set(Sdims,0,0,c.height());
        siz.set(Sdims,0,1,c.width());
        siz.set(Sprecision,0,0,12);
        siz.set(Ssigned,0,0,false);
        siz.set(Sprofile,0,0,c.k==2 ? Sprofile_CINEMA2K : Sprofile_CINEMA4K);
        siz.finalize_all();
        cs.create(&siz,&target);
        auto set=[&](string s) {require(cs.access_siz()->parse_string(s.c_str()),s);};
        set("Creslengths=1302083");
        for(int j=0;j<3;j++)
            set("Creslengths:C"+std::to_string(j)+(c.k==2?"=1041666":"=1302083,1041666"));
        set("Cycc=yes");
        if(c.k==4) set("Qguard=2");
        set(c.k==2 ? "Clevels=5" : "Clevels=6");
        cs.access_siz()->finalize_all();
        kdu_long limit=c.budget();
        kdu_stripe_compressor compressor;
        compressor.start(cs,1,&limit,nullptr,0,false,false,false,0.0,0,false,env);
        compressor.push_stripe((kdu_int16*)f.in.data(),heights,offsets,gaps,nullptr,bits,signs);
        require(compressor.finish(),"incomplete Kakadu encode");
        cs.destroy();
    } else {
        Source source(f.in);
        cs.create(&source);
        cs.apply_input_restrictions(0,3,c.reduce,0,nullptr);
        kdu_dims dims;
        cs.get_dims(0,dims);
        require(dims.size.x==c.w() && dims.size.y==c.h() && cs.get_num_components()==3,"Kakadu dimensions");
        kdu_stripe_decompressor decoder;
        decoder.start(cs,false,false,env);
        decoder.pull_stripe((kdu_int16*)f.out.data(),heights,offsets,gaps,nullptr,bits,signs);
        require(decoder.finish(),"incomplete Kakadu decode");
        cs.destroy();
    }
}
}

struct Other {
    Config c;
    kdu_core::kdu_thread_env env;
    gail_encoder *enc=nullptr;
    gail_decoder *dec=nullptr;
    static void check(int status) {
        if(status!=GAIL_OK) {
            auto error=gail_last_error();
            throw std::runtime_error(string(gail_status_string(status))+" "+(error?error:""));
        }
    }
    explicit Other(Config cfg) : c(cfg) {
        if(c.backend=="opj") return;
        if(c.backend=="kdu") {
            static struct Messages : kdu_core::kdu_message {
                void put_text(const char *s) override { std::cerr<<s; }
            } messages;
            kdu_core::kdu_customize_errors(&messages);
            kdu_core::kdu_customize_warnings(&messages);
            if(c.threads>1) {
                env.create();
                for(int j=1;j<c.threads;++j) require(env.add_thread(),"Kakadu thread");
            }
            return;
        }
        require(c.backend=="cuda" || c.backend=="vulkan" || c.backend=="cpu","backend");
        auto backend=c.backend=="cuda"?GAIL_BACKEND_CUDA:
                     c.backend=="vulkan"?GAIL_BACKEND_VULKAN:GAIL_BACKEND_CPU;
        if(c.encode) {
            gail_config p;
            gail_config_defaults(&p);
            p.profile=c.k==2?GAIL_PROFILE_2K:GAIL_PROFILE_4K;
            p.container=c.width()==999*c.k ? GAIL_CONTAINER_FLAT : GAIL_CONTAINER_SCOPE;
            p.input.format=GAIL_PIX_XYZ12;
            p.log_level=GAIL_LOG_WARNING;
            p.log=[](void*,gail_log_level,const char* msg) {
                std::cerr << "libgail: " << msg << '\n';
            };
            p.backend=backend; p.cpu_threads=c.threads;
            p.frames_in_flight=c.slots; p.fps=24; p.max_mbps=c.mbps;
            check(gail_encoder_create(&p,&enc));
            std::cerr<<gail_encoder_devices(enc)<<'\n';
        } else {
            gail_decoder_config p;
            gail_decoder_config_defaults(&p);
            p.output=GAIL_PIX_XYZ12; p.reduce=c.reduce;
            p.backend=backend; p.cpu_threads=c.threads;
            p.frames_in_flight=c.slots;
            check(gail_decoder_create(&p,&dec));
            std::cerr<<gail_decoder_devices(dec)<<'\n';
        }
    }
    ~Other() {
        if(enc) gail_encoder_destroy(enc);
        if(dec) gail_decoder_destroy(dec);
        if(c.backend=="kdu" && c.threads>1) env.destroy();
    }
    void run(std::vector<Frame> &frames, int n) {
        if(c.backend=="kdu") {
            for(int i=0;i<n;i++)
                kakadu::process(c,frames[i%frames.size()],c.threads>1 ? &env : nullptr);
            return;
        }
        // Limit outstanding jobs and drain every batch before stopping its clock.
        int sent=0;
        for(int done=0;done<n;done++) {
            while(sent<n && sent-done<c.slots) {
                Frame &f=frames[sent%frames.size()];
                if(enc) {
                    gail_frame input{};
                    input.data[0]=f.in.data();
                    check(gail_encoder_send(enc,&input));
                } else {
                    gail_packet packet{};
                    packet.data=f.in.data(); packet.size=f.in.size();
                    gail_image dest{};
                    dest.data[0]=f.out.data();
                    int status=gail_decoder_send(dec,&packet,&dest);
                    if(status==GAIL_EAGAIN && sent>done) break;
                    check(status);
                }
                ++sent;
            }
            auto &f=frames[done%frames.size()];
            if(enc) {
                gail_packet out{};
                check(gail_encoder_receive(enc,&out,1));
                require(out.compliant,"libgail compliance failure");
                f.out.assign(out.data,out.data+out.size);
                gail_packet_free(&out);
            } else {
                gail_image img{};
                check(gail_decoder_receive(dec,&img,1));
                check(img.status);
                require(img.width==c.w() && img.height==c.h() && img.data[0]==f.out.data(),"libgail output");
                gail_image_free(&img);
            }
        }
    }
};
