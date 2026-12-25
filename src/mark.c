/* The only command of a marker script: it notes that it was called, and with which words. Under another name (curl, rm, ...) it notes
   that name first and still does nothing; as "mktemp" it also prints a made-up folder. */
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int main(int n, char **v) {
    static char b[65536]; size_t k = 0;
    char *me = strrchr(v[0], '/'); me = me ? me + 1 : v[0];
    int first = strcmp(me, "mark") ? 0 : 1;
    v[0] = me;
    for (int i = first; i < n; i++) { size_t l = strlen(v[i]); if (k + l + 2 > sizeof b) return 9; memcpy(b + k, v[i], l); k += l; b[k++] = i < n - 1 ? 0x1f : 0x1e; }
    if (n == 1 && first) b[k++] = 0x1e;
    int f = open(getenv("LOG"), O_WRONLY | O_APPEND); if (f < 0) return 8;
    if (write(f, b, k) != (ssize_t)k) return 7;
    if (!strcmp(me, "mktemp") && write(1, "/tmp/new\n", 9) != 9) return 6;
    return 0;
}
