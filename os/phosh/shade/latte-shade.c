/*
 * Phosh quick-settings plugin for the Mi Pad 2: readings beside the brightness slider.
 * On its left the light sensor, on its right the brightness and what the backlight draws.
 *
 * The plugin's own widget stays hidden. It only finds the slider in the same window.
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#include <gio/gio.h>
#include <gtk/gtk.h>

#define POINT "phosh-quick-setting-widget"
#define BACKLIGHT "/sys/class/backlight/lcd-backlight/"
/* Pairs "brightness milliwatts", one per line, in rising order; without them no power is shown */
#define POWER_FILE "/etc/latte-backlight-power"

#define LATTE_TYPE_SHADE (latte_shade_get_type ())
G_DECLARE_FINAL_TYPE (LatteShade, latte_shade, LATTE, SHADE, GtkBin)

struct _LatteShade {
  GtkBin     parent;
  GtkWidget *scale;    /* weak */
  GtkWidget *light;    /* weak */
  GtkWidget *screen;   /* weak */
  char      *sensor;   /* directory of the light sensor */
  guint      timer;
  guint      attaching;
  gboolean   reading;
};
G_DEFINE_DYNAMIC_TYPE (LatteShade, latte_shade, GTK_TYPE_BIN)


static double
read_number (const char *dir, const char *name, double missing)
{
  g_autofree char *path = g_strconcat (dir, name, NULL);
  g_autofree char *text = NULL;

  return g_file_get_contents (path, &text, NULL, NULL) ? g_ascii_strtod (text, NULL) : missing;
}


static char *
find_light_sensor (void)
{
  const char *root = "/sys/bus/iio/devices/";
  g_autoptr (GDir) dir = g_dir_open (root, 0, NULL);
  const char *entry;

  while (dir && (entry = g_dir_read_name (dir))) {
    g_autofree char *base = g_strconcat (root, entry, "/", NULL);
    g_autofree char *path = g_strconcat (base, "name", NULL);
    g_autofree char *name = NULL;

    if (g_file_get_contents (path, &name, NULL, NULL) && g_str_equal (g_strstrip (name), "als"))
      return g_steal_pointer (&base);
  }
  return NULL;
}


/* The sensor needs a moment to wake up, so it is read off the main loop */
static void
read_light (GTask *task, gpointer source, gpointer data, GCancellable *cancel)
{
  const char *dir = data;
  double raw = read_number (dir, "in_illuminance_raw", -1);
  double lux = raw < 0 ? -1 : raw * read_number (dir, "in_illuminance_scale", 1);

  g_task_return_int (task, lux < 0 ? -1 : (gssize) (lux * 10 + 0.5));
}


static void
show_light (GObject *source, GAsyncResult *result, gpointer data)
{
  LatteShade *self = LATTE_SHADE (source);
  gssize lux = g_task_propagate_int (G_TASK (result), NULL);
  g_autofree char *text = NULL;

  self->reading = FALSE;
  if (!self->light)
    return;
  if (lux < 0)
    text = g_strdup ("");
  else if (lux < 100)
    text = g_strdup_printf ("%d,%d лк", (int) (lux / 10), (int) (lux % 10));
  else
    text = g_strdup_printf ("%d лк", (int) (lux / 10));
  gtk_label_set_text (GTK_LABEL (self->light), text);
}


static double
backlight_milliwatts (double level)
{
  g_autofree char *text = NULL;
  g_auto (GStrv) lines = NULL;
  double x0 = 0, y0 = 0, x, y;
  gboolean first = TRUE;

  if (!g_file_get_contents (POWER_FILE, &text, NULL, NULL))
    return -1;
  lines = g_strsplit (text, "\n", -1);
  for (int i = 0; lines[i]; i++) {
    char *end = NULL;

    x = g_ascii_strtod (lines[i], &end);
    if (end == lines[i])
      continue;
    y = g_ascii_strtod (end, NULL);
    if (level <= x)
      return first || x <= x0 ? y : y0 + (y - y0) * (level - x0) / (x - x0);
    x0 = x, y0 = y, first = FALSE;
  }
  return first ? -1 : y0;
}


static gboolean
update (gpointer data)
{
  LatteShade *self = data;
  double level, top, power;
  g_autofree char *text = NULL;

  if (!self->scale || !gtk_widget_get_mapped (self->scale)) {
    self->timer = 0;
    return G_SOURCE_REMOVE;
  }
  level = read_number (BACKLIGHT, "brightness", -1);
  top = read_number (BACKLIGHT, "max_brightness", 0);
  if (self->screen && level >= 0 && top > 0) {
    int percent = (int) (level * 100 / top + 0.5);

    power = backlight_milliwatts (level);
    if (power < 0) {
      text = g_strdup_printf ("%d %%", percent);
    } else {
      int tenths = (int) (power / 100 + 0.5);
      text = g_strdup_printf ("%d %%\n≈ %d,%d Вт", percent, tenths / 10, tenths % 10);
    }
    gtk_label_set_text (GTK_LABEL (self->screen), text);
  }
  if (self->sensor && !self->reading) {
    g_autoptr (GTask) task = g_task_new (self, NULL, show_light, NULL);

    self->reading = TRUE;
    g_task_set_task_data (task, g_strdup (self->sensor), g_free);
    g_task_run_in_thread (task, read_light);
  }
  return G_SOURCE_CONTINUE;
}


/* The shade is closed most of the time: nothing is read then */
static void
start (LatteShade *self)
{
  if (self->timer || !self->scale || !gtk_widget_get_mapped (self->scale))
    return;
  self->timer = g_timeout_add (500, update, self);
  update (self);
}


static void
look_for_icon (GtkWidget *widget, gpointer found)
{
  const char *icon = NULL;

  if (GTK_IS_IMAGE (widget) && gtk_image_get_storage_type (GTK_IMAGE (widget)) == GTK_IMAGE_ICON_NAME)
    gtk_image_get_icon_name (GTK_IMAGE (widget), &icon, NULL);
  if (g_strcmp0 (icon, "display-brightness-symbolic") == 0)
    *(gboolean *) found = TRUE;
}


/* The slider is the one that stands beside the brightness icon */
static void
look_for_slider (GtkWidget *widget, gpointer data)
{
  GtkWidget **found = data;

  if (*found)
    return;
  if (GTK_IS_SCALE (widget)) {
    gboolean icon = FALSE;

    gtk_container_forall (GTK_CONTAINER (gtk_widget_get_parent (widget)), look_for_icon, &icon);
    if (icon)
      *found = widget;
  } else if (GTK_IS_CONTAINER (widget)) {
    gtk_container_forall (GTK_CONTAINER (widget), look_for_slider, found);
  }
}


static GtkWidget *
add_label (GtkBox *box, GtkWidget **place, int width)
{
  GtkWidget *label = gtk_label_new ("");
  PangoAttrList *attributes = pango_attr_list_new ();

  pango_attr_list_insert (attributes, pango_attr_scale_new (0.85));
  gtk_label_set_attributes (GTK_LABEL (label), attributes);
  pango_attr_list_unref (attributes);
  gtk_label_set_width_chars (GTK_LABEL (label), width);  /* the slider must not move as digits change */
  gtk_label_set_justify (GTK_LABEL (label), GTK_JUSTIFY_CENTER);
  gtk_box_pack_start (box, label, FALSE, FALSE, 0);
  gtk_widget_show (label);
  *place = label;
  g_object_add_weak_pointer (G_OBJECT (label), (gpointer *) place);
  return label;
}


static gboolean
attach (gpointer data)
{
  LatteShade *self = data;
  GtkWidget *slider = NULL, *box, *tile = gtk_widget_get_parent (GTK_WIDGET (self));
  int position = 0;

  self->attaching = 0;
  if (GTK_IS_FLOW_BOX_CHILD (tile)) {  /* no empty tile among the buttons */
    gtk_widget_set_no_show_all (tile, TRUE);
    gtk_widget_hide (tile);
  }
  if (self->scale)
    return G_SOURCE_REMOVE;
  look_for_slider (gtk_widget_get_toplevel (GTK_WIDGET (self)), &slider);
  box = slider ? gtk_widget_get_parent (slider) : NULL;
  if (!GTK_IS_BOX (box)) {
    g_warning ("latte-shade: the brightness slider is not there");
    return G_SOURCE_REMOVE;
  }
  self->scale = slider;
  g_object_add_weak_pointer (G_OBJECT (slider), (gpointer *) &self->scale);
  gtk_container_child_get (GTK_CONTAINER (box), slider, "position", &position, NULL);
  gtk_box_reorder_child (GTK_BOX (box), add_label (GTK_BOX (box), &self->light, 7), position);
  add_label (GTK_BOX (box), &self->screen, 8);
  g_signal_connect_object (slider, "map", G_CALLBACK (start), self, G_CONNECT_SWAPPED);
  g_signal_connect_object (slider, "value-changed", G_CALLBACK (start), self, G_CONNECT_SWAPPED);
  start (self);
  return G_SOURCE_REMOVE;
}


/* The window is still being put together at this moment */
static void
on_hierarchy_changed (LatteShade *self)
{
  if (!self->attaching)
    self->attaching = g_idle_add (attach, self);
}


static void
drop_label (GtkWidget **place)
{
  GtkWidget *label = *place;

  if (label) {
    g_object_remove_weak_pointer (G_OBJECT (label), (gpointer *) place);
    *place = NULL;
    gtk_widget_destroy (label);
  }
}


static void
latte_shade_dispose (GObject *object)
{
  LatteShade *self = LATTE_SHADE (object);

  g_clear_handle_id (&self->timer, g_source_remove);
  g_clear_handle_id (&self->attaching, g_source_remove);
  drop_label (&self->light);
  drop_label (&self->screen);
  if (self->scale)
    g_object_remove_weak_pointer (G_OBJECT (self->scale), (gpointer *) &self->scale);
  self->scale = NULL;
  g_clear_pointer (&self->sensor, g_free);
  G_OBJECT_CLASS (latte_shade_parent_class)->dispose (object);
}


static void
latte_shade_class_init (LatteShadeClass *klass)
{
  G_OBJECT_CLASS (klass)->dispose = latte_shade_dispose;
}


static void
latte_shade_class_finalize (LatteShadeClass *klass)
{
}


static void
latte_shade_init (LatteShade *self)
{
  self->sensor = find_light_sensor ();
  gtk_widget_set_no_show_all (GTK_WIDGET (self), TRUE);
  g_signal_connect (self, "hierarchy-changed", G_CALLBACK (on_hierarchy_changed), NULL);
}


char **g_io_phosh_plugin_latte_shade_query (void);

void
g_io_module_load (GIOModule *module)
{
  g_type_module_use (G_TYPE_MODULE (module));
  latte_shade_register_type (G_TYPE_MODULE (module));
  g_io_extension_point_implement (POINT, LATTE_TYPE_SHADE, "latte-shade", 10);
}


void
g_io_module_unload (GIOModule *module)
{
}


char **
g_io_phosh_plugin_latte_shade_query (void)
{
  char *points[] = { POINT, NULL };

  return g_strdupv (points);
}
