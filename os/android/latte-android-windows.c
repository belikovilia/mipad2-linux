/* Android windows (Waydroid) on the Mi Pad 2: every one is shown over the whole screen, the camera
 * bridge works while there is one, and a minute after the last is closed Android is stopped, because
 * it keeps several hundred MB.
 *
 * phoc 0.38 crashes when a window is asked to be full-screen without naming the output (this is what
 * `wlrctl toplevel fullscreen` does), so the output is always given here. */
#include <poll.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/wait.h>
#include <time.h>
#include <wayland-client.h>
#include "toplevel.h"

#define QUIET 60  /* seconds without windows after which Android is stopped */
#define LOST 300  /* the same when no window was seen at all: a start may be slow */

struct window {
    struct wl_list link;
    struct zwlr_foreign_toplevel_handle_v1 *handle;
    bool android, active, was_active, full;
};

static struct wl_list windows;
static struct wl_output *output;
static struct zwlr_foreign_toplevel_manager_v1 *manager;
static int count;
static time_t empty_since;
static bool seen;

static time_t now(void)
{
    struct timespec t;
    clock_gettime(CLOCK_BOOTTIME, &t);
    return t.tv_sec;
}

static void run(const char *command)
{
    if (system(command) == -1)
        perror(command);
}

static void changed(int by)
{
    int before = count;

    count += by;
    if (!before && count) {
        seen = true;
        run("systemctl --user start --no-block latte-android-camera.service");
    } else if (before && !count) {
        empty_since = now();
    }
}

static void on_title(void *d, struct zwlr_foreign_toplevel_handle_v1 *h, const char *t) {}
static void on_output(void *d, struct zwlr_foreign_toplevel_handle_v1 *h, struct wl_output *o) {}
static void on_parent(void *d, struct zwlr_foreign_toplevel_handle_v1 *h, struct zwlr_foreign_toplevel_handle_v1 *p) {}

static void on_app(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, const char *app)
{
    struct window *w = data;
    bool android = !strncasecmp(app, "waydroid", 8);

    if (android != w->android) {
        w->android = android;
        changed(android ? 1 : -1);
    }
}

static void on_state(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, struct wl_array *states)
{
    struct window *w = data;
    uint32_t *state;

    w->active = w->full = false;
    wl_array_for_each(state, states) {
        if (*state == ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_ACTIVATED)
            w->active = true;
        if (*state == ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_FULLSCREEN)
            w->full = true;
    }
}

static void on_done(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle)
{
    struct window *w = data;

    /* once for every time the window comes to the front: Phosh ends full screen when another covers it */
    if (w->android && w->active && !w->was_active && !w->full && output)
        zwlr_foreign_toplevel_handle_v1_set_fullscreen(handle, output);
    w->was_active = w->active && w->android;
}

static void on_closed(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle)
{
    struct window *w = data;

    if (w->android)
        changed(-1);
    zwlr_foreign_toplevel_handle_v1_destroy(handle);
    wl_list_remove(&w->link);
    free(w);
}

static const struct zwlr_foreign_toplevel_handle_v1_listener window_events = {
    .title = on_title, .app_id = on_app, .output_enter = on_output, .output_leave = on_output,
    .state = on_state, .done = on_done, .closed = on_closed, .parent = on_parent,
};

static void on_window(void *data, struct zwlr_foreign_toplevel_manager_v1 *m, struct zwlr_foreign_toplevel_handle_v1 *handle)
{
    struct window *w = calloc(1, sizeof(*w));

    if (!w)
        exit(1);
    w->handle = handle;
    wl_list_insert(&windows, &w->link);
    zwlr_foreign_toplevel_handle_v1_add_listener(handle, &window_events, w);
}

static void on_finished(void *data, struct zwlr_foreign_toplevel_manager_v1 *m) { exit(1); }

static const struct zwlr_foreign_toplevel_manager_v1_listener manager_events = {
    .toplevel = on_window, .finished = on_finished,
};

static void on_global(void *data, struct wl_registry *registry, uint32_t name, const char *interface, uint32_t version)
{
    if (!output && !strcmp(interface, wl_output_interface.name))
        output = wl_registry_bind(registry, name, &wl_output_interface, 1);
    else if (!strcmp(interface, zwlr_foreign_toplevel_manager_v1_interface.name))
        manager = wl_registry_bind(registry, name, &zwlr_foreign_toplevel_manager_v1_interface, version < 3 ? version : 3);
}

static void on_global_remove(void *data, struct wl_registry *registry, uint32_t name) {}

static const struct wl_registry_listener registry_events = { on_global, on_global_remove };

int main(void)
{
    struct wl_display *display = wl_display_connect(NULL);

    if (!display) {
        fputs("no display\n", stderr);
        return 1;
    }
    wl_list_init(&windows);
    empty_since = now();
    wl_registry_add_listener(wl_display_get_registry(display), &registry_events, NULL);
    wl_display_roundtrip(display);
    if (!manager || wl_proxy_get_version((struct wl_proxy *)manager) < 2) {
        fputs("the compositor does not tell about windows\n", stderr);
        return 1;
    }
    zwlr_foreign_toplevel_manager_v1_add_listener(manager, &manager_events, NULL);

    for (;;) {
        struct pollfd fd = { wl_display_get_fd(display), POLLIN, 0 };

        if (wl_display_dispatch_pending(display) < 0 || wl_display_flush(display) < 0)
            return 1;
        if (poll(&fd, 1, count ? -1 : seen ? 10000 : 60000) > 0 && wl_display_dispatch(display) < 0)
            return 1;
        if (!count && now() - empty_since >= (seen ? QUIET : LOST)) {
            /* one that was started a moment ago has no window yet */
            int status = system("young=; for p in $(pgrep -u \"$(id -u)\" -f '/usr/bin/[w]aydroid '); do found=1; "
                                "[ \"$(ps -o etimes= -p $p)\" -lt 150 ] && young=1; done; "
                                "[ \"$young\" ] && exit 9; systemctl --user stop latte-android-camera.service; "
                                "[ -z \"$found\" ] || waydroid session stop");
            if (WIFEXITED(status) && WEXITSTATUS(status) == 9) {
                empty_since = now() - (seen ? QUIET : LOST) + 15;
                continue;
            }
            seen = false;
            empty_since = now();
        }
    }
}
