/* Restrict only this disposable child; use synthetic files supplied by test. */
#define _GNU_SOURCE
#include <linux/landlock.h>
#include <sys/syscall.h>
#include <sys/prctl.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <errno.h>

static int opens(const char *path, int flags) {
    int fd = open(path, flags | O_CLOEXEC);
    if (fd < 0) return errno == EACCES || errno == EPERM ? 0 : -1;
    close(fd);
    return 1;
}
int main(int argc, char **argv) {
    if (argc != 3) return 2;
    int abi = syscall(SYS_landlock_create_ruleset, NULL, 0, LANDLOCK_CREATE_RULESET_VERSION);
    if (abi < 1) { perror("Landlock ABI unavailable"); return 77; }
    if (opens(argv[1], O_RDONLY) != 1 || opens(argv[2], O_RDONLY) != 1 ||
        opens(argv[1], O_WRONLY) != 1 || opens(argv[2], O_WRONLY) != 1) return 3;
    struct landlock_ruleset_attr rules = {
        .handled_access_fs = LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_WRITE_FILE
    };
    int rs = syscall(SYS_landlock_create_ruleset, &rules, sizeof(rules), 0);
    if (rs < 0) { perror("create ruleset"); return 4; }
    int path = open(argv[1], O_PATH | O_CLOEXEC);
    if (path < 0) return 5;
    struct landlock_path_beneath_attr allow = {
        .allowed_access = LANDLOCK_ACCESS_FS_READ_FILE, .parent_fd = path
    };
    if (syscall(SYS_landlock_add_rule, rs, LANDLOCK_RULE_PATH_BENEATH, &allow, 0) < 0) return 6;
    close(path);
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) ||
        syscall(SYS_landlock_restrict_self, rs, 0)) { perror("restrict self"); return 7; }
    close(rs);
    int read_allowed = opens(argv[1], O_RDONLY);
    int read_outside = opens(argv[2], O_RDONLY);
    int write_allowed = opens(argv[1], O_WRONLY);
    int write_outside = opens(argv[2], O_WRONLY);
    printf("abi=%d read_allowed=%d read_outside=%d write_allowed=%d write_outside=%d\n",
            abi, read_allowed, read_outside, write_allowed, write_outside);
    return !(read_allowed == 1 && read_outside == 0 && write_allowed == 0 && write_outside == 0);
}
