/*
 * Goes between Android's buffer allocator (minigbm) and its libgbm_mesa_wrapper.so.
 *
 * minigbm allocates a one-dimensional buffer (a JPEG photo, a video frame in a format unknown to Mesa) as an image
 * 4096 pixels wide, but imports and maps the same buffer as an image of one very long line. No Intel chip knows such
 * a width, and the driver of this one (crocus) then reads past the end: the camera service crashed at every photo.
 * Here the import and the mapping get the size that was allocated.
 *
 * The original library must lie beside this one as libgbm_mesa_wrapper_orig.so.
 * Build: build-gbm-wrapper.sh.
 */
#include <stdint.h>

#define ORIGINAL "libgbm_mesa_wrapper_orig.so"
#define WIDTH 4096

struct gbm_ops {	/* as in gbm_mesa_driver/gbm_mesa_wrapper.h */
	uint32_t (*get_gbm_format)(uint32_t);
	void *(*dev_create)(int);
	void (*dev_destroy)(void *);
	int (*alloc)(void *);
	void *(*import)(void *gbm, int fd, uint32_t w, uint32_t h, uint32_t stride, uint64_t modifier, uint32_t format);
	void (*free)(void *);
	void (*map)(void *bo, int w, int h, void **addr, void **data);
	void (*unmap)(void *, void *);
};

/* Android's libdl.so, which every process has loaded */
extern void *dlopen(const char *, int);
extern void *dlsym(void *, const char *);

static struct gbm_ops original, ops;

static void *import(void *gbm, int fd, uint32_t w, uint32_t h, uint32_t stride, uint64_t modifier, uint32_t format)
{
	if (h == 1 && w > WIDTH) {
		h = (w + WIDTH - 1) / WIDTH;
		w = stride = WIDTH;
	}
	return original.import(gbm, fd, w, h, stride, modifier, format);
}

static void map(void *bo, int w, int h, void **addr, void **data)
{
	if (h == 1 && w > WIDTH) {
		h = (w + WIDTH - 1) / WIDTH;
		w = WIDTH;
	}
	original.map(bo, w, h, addr, data);
}

__attribute__((visibility("default"))) struct gbm_ops *get_gbm_ops(void)
{
	void *lib = dlopen(ORIGINAL, 2 /* RTLD_NOW */);
	struct gbm_ops *(*get)(void) = lib ? (struct gbm_ops *(*)(void))dlsym(lib, "get_gbm_ops") : 0;

	if (!get)
		return 0;
	original = ops = *get();
	ops.import = import;
	ops.map = map;
	return &ops;
}
