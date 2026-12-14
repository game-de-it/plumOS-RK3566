// Link GCC 14's integer conversions to the glibc 2.36 ABI on RK3566.
// The CUE/ISO readers use ordinary decimal and hexadecimal numbers.
#define COMPAT(type, fn) \
extern "C" type legacy_##fn(const char*,char**,int) asm(#fn); \
extern "C" type __wrap___isoc23_##fn(const char *s, char **end, int base) { \
    return legacy_##fn(s,end,base); \
}
COMPAT(long, strtol)
COMPAT(long long, strtoll)
COMPAT(unsigned long, strtoul)
