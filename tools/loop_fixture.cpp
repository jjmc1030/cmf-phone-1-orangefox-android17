#include <cassert>
#include <filesystem>
#include <cstring>
#include <string>
#include <regex>
#include <fcntl.h>
#include <linux/loop.h>
#include <linux/fs.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cstdarg>
struct twrpApex { bool loadApexImage(std::string, size_t); };
static bool configured, mounted, reject, rejectMount;
static int loopfd, payloadfd;
static int testOpen(const char* path,int flags) {
    if (!strcmp(path,"/dev/block/loop7")) return loopfd=open("/dev/null",O_RDONLY);
    return payloadfd=open(path,flags);
}
static int testIoctl(int fd,int op,...) {
    assert(fd==loopfd);
    if(op==LOOP_CONFIGURE) {
        va_list args;
        va_start(args,op);
        auto *cfg=va_arg(args,struct loop_config*);
        va_end(args);
        struct stat st{};
        assert(cfg->fd==payloadfd && fstat(cfg->fd,&st)==0 && st.st_size>0);
        assert(cfg->info.lo_sizelimit==0 || cfg->info.lo_sizelimit==static_cast<unsigned long long>(st.st_size));
        assert(cfg->info.lo_flags==(LO_FLAGS_READ_ONLY|LO_FLAGS_AUTOCLEAR));
        configured=true;
        return reject ? -1 : 0;
    }
    if(op==LOOP_SET_STATUS64) {
        va_list args;
        va_start(args,op);
        auto *info=va_arg(args,struct loop_info64*);
        va_end(args);
        assert(info->lo_sizelimit!=~0ULL);
    }
    return 0;
}
static int testMount(const char* loop,const char*,const char*,unsigned long flags,const void*) {
    assert(configured && fcntl(loopfd,F_GETFD)>=0 && (flags&MS_RDONLY));
    if (rejectMount) return -1;
    mounted=true;
    return 0;
}
#define open testOpen
#define ioctl testIoctl
#define mount testMount
#define mkdir(a,b) 0
#define LOGERR(...) ((void)0)
#define LOGINFO(...) ((void)0)
#define strlcpy(a,b,c) strncpy(a,b,c)
#define APEX_BASE "/apex/"
// FUNCTION
int main(int argc,char** argv) {
    twrpApex apex;
    assert(apex.loadApexImage(argv[1],7));
    assert(configured && mounted && fcntl(loopfd,F_GETFD)==-1);
    assert(fcntl(payloadfd,F_GETFD)==-1);
    reject=true; mounted=false;
    assert(!apex.loadApexImage(argv[1],7));
    assert(!mounted && fcntl(loopfd,F_GETFD)==-1);
    assert(fcntl(payloadfd,F_GETFD)==-1);
    reject=false; rejectMount=true; configured=false;
    assert(!apex.loadApexImage(argv[1],7));
    assert(configured && !mounted && fcntl(loopfd,F_GETFD)==-1);
    assert(fcntl(payloadfd,F_GETFD)==-1);
}
