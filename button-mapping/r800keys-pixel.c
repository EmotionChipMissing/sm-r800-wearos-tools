/* SM-R800 input helper, adapted from Depth118/galaxy-watch-wearos (MIT).
 * The top key opens Recents on a tap and launches Gemini on a hold.
 * The bottom key and bezel retain the port's existing behavior.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <linux/uinput.h>
#include <poll.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define HOLD_MS 600
#define POWER_HOLD_MS 800
#define DOUBLE_MS 350
#define DECON_STATE "/sys/devices/platform/148b0000.decon_f/decon_power_state"
#define RECENTS "com.google.android.wearable.sysui/com.google.android.clockwork.sysui.experiences.globallauncher.RecentsActivity"

static long now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000L + t.tv_nsec / 1000000;
}

static void launch(bool assistant)
{
    pid_t child = fork();
    if (child == 0) {
        setsid();
        if (fork() == 0) {
            if (assistant) {
                execl("/system/bin/am", "am", "start", "-a", "android.intent.action.ASSIST",
                      "-p", "com.google.android.wearable.assistant", (char *)0);
            } else {
                execl("/system/bin/am", "am", "start", "-n", RECENTS, (char *)0);
            }
            _exit(127);
        }
        _exit(0);
    }
    if (child > 0) {
        while (waitpid(child, NULL, 0) < 0 && errno == EINTR) {}
    }
}

static void emit(int fd, int type, int code, int value)
{
    struct input_event ev = {.type = type, .code = code, .value = value};
    if (write(fd, &ev, sizeof(ev)) != (ssize_t)sizeof(ev))
        perror("uinput write");
}

static void key(int fd, int code, int value)
{
    emit(fd, EV_KEY, code, value);
    emit(fd, EV_SYN, SYN_REPORT, 0);
}

static void tap(int fd, int code)
{
    key(fd, code, 1);
    key(fd, code, 0);
}

static int make_uinput(void)
{
    const int codes[] = {KEY_WAKEUP, KEY_HOMEPAGE, KEY_POWER};
    struct uinput_user_dev keyboard = {
        .name = "r800-keys", .id = {.bustype = BUS_VIRTUAL, .vendor = 0x0800, .product = 0x0001}
    };
    int fd = open("/dev/uinput", O_WRONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0)
        return -1;
    if (ioctl(fd, UI_SET_EVBIT, EV_KEY) < 0)
        goto fail;
    for (size_t i = 0; i < sizeof(codes) / sizeof(*codes); i++) {
        if (ioctl(fd, UI_SET_KEYBIT, codes[i]) < 0)
            goto fail;
    }
    if (write(fd, &keyboard, sizeof(keyboard)) != (ssize_t)sizeof(keyboard) || ioctl(fd, UI_DEV_CREATE) < 0)
        goto fail;
    return fd;
fail:
    close(fd);
    return -1;
}

enum display_state { OFF, AMBIENT, AWAKE };

static enum display_state display_state(void)
{
    char value[16] = "";
    int fd = open(DECON_STATE, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return OFF;
    ssize_t count = read(fd, value, sizeof(value) - 1);
    close(fd);
    if (count < 2)
        return OFF;
    if (strncmp(value, "LP", 2) == 0)
        return AMBIENT;
    if (strncmp(value, "ON", 2) == 0 || strncmp(value, "HBM", 3) == 0)
        return AWAKE;
    return OFF;
}

static int wait_until(int timeout, long deadline, long now)
{
    if (deadline) {
        int delay = deadline > now ? (int)(deadline - now) : 0;
        if (timeout < 0 || delay < timeout)
            return delay;
    }
    return timeout;
}

int main(int argc, char **argv)
{
    struct pollfd inputs[8];
    int count = 0, top = -1, bottom = -1;
    long top_due = 0, bottom_due = 0, home_due = 0;
    long power_down = 0, power_up = 0, last_ambient_wake = 0;
    bool top_pressed = false, bottom_pressed = false, bottom_wake_only = false;
    if (argc < 2 || argc > 9) {
        fprintf(stderr, "usage: r800keys <top button eventN> [other eventN ...]\n");
        return 2;
    }
    for (int i = 1; i < argc; i++) {
        char name[64] = "";
        int fd = open(argv[i], O_RDONLY | O_CLOEXEC);
        if (fd < 0)
            continue;
        ioctl(fd, EVIOCGNAME(sizeof(name)), name);
        if (strcmp(name, "gpio_keys") == 0)
            top = count;
        if (strcmp(name, "s2mpw02-power-keys") == 0)
            bottom = count;
        inputs[count++] = (struct pollfd){.fd = fd, .events = POLLIN};
    }
    int out = make_uinput();
    if (top < 0 || bottom < 0 || out < 0 || ioctl(inputs[top].fd, EVIOCGRAB, 1) < 0 ||
        ioctl(inputs[bottom].fd, EVIOCGRAB, 1) < 0) {
        fprintf(stderr, "r800keys: could not take control of both buttons\n");
        return 1;
    }

    for (;;) {
        long now = now_ms();
        int delay = wait_until(-1, top_due, now);
        delay = wait_until(delay, bottom_due, now);
        delay = wait_until(delay, power_up, now);
        delay = wait_until(delay, home_due, now);
        int ready = poll(inputs, count, delay);
        if (ready < 0 && errno != EINTR)
            return 1;
        now = now_ms();
        if (top_due && now >= top_due) {
            top_due = 0;
            launch(true);
        }
        if (bottom_due && now >= bottom_due) {
            bottom_due = 0;
            home_due = 0;
            power_down = now;
            key(out, KEY_POWER, 1);
        }
        if (power_up && now >= power_up) {
            power_up = power_down = 0;
            key(out, KEY_POWER, 0);
        }
        if (home_due && now >= home_due) {
            home_due = 0;
            tap(out, KEY_HOMEPAGE);
        }
        if (ready <= 0)
            continue;
        for (int i = 0; i < count; i++) {
            struct input_event ev;
            if (!(inputs[i].revents & POLLIN) || read(inputs[i].fd, &ev, sizeof(ev)) != (ssize_t)sizeof(ev))
                continue;
            if (i == top && ev.type == EV_KEY && ev.code == KEY_BACK) {
                if (ev.value == 1 && !top_pressed) {
                    top_pressed = true;
                    top_due = now_ms() + HOLD_MS;
                    if (display_state() != AWAKE)
                        tap(out, KEY_WAKEUP);
                } else if (ev.value == 0 && top_pressed) {
                    top_pressed = false;
                    if (top_due) {
                        top_due = 0;
                        launch(false);
                    }
                }
                continue;
            }
            if (i == bottom && ev.type == EV_KEY && ev.code == KEY_POWER) {
                if (ev.value == 1 && !bottom_pressed && !power_down) {
                    bottom_pressed = true;
                    bottom_due = now_ms() + HOLD_MS;
                    bottom_wake_only = display_state() != AWAKE;
                    if (bottom_wake_only)
                        tap(out, KEY_WAKEUP);
                } else if (ev.value == 0 && bottom_pressed) {
                    bottom_pressed = false;
                    bottom_due = 0;
                    if (power_down) {
                        power_up = power_down + POWER_HOLD_MS;
                    } else if (!bottom_wake_only) {
                        if (home_due) {
                            home_due = 0;
                            launch(true);
                        } else {
                            home_due = now_ms() + DOUBLE_MS;
                        }
                    }
                }
                continue;
            }
            bool interaction = (ev.type == EV_KEY && ev.value == 1) ||
                (ev.type == EV_ABS && ev.code == ABS_MT_TRACKING_ID && ev.value >= 0) ||
                (ev.type == EV_REL && ev.value != 0);
            if (interaction && now - last_ambient_wake >= 500 && display_state() == AMBIENT) {
                tap(out, KEY_WAKEUP);
                last_ambient_wake = now;
            }
        }
    }
}
