/*
 * Phosh quick-settings plugin for the Mi Pad 2.
 * The tile switches between full-screen apps and windows that can be moved and resized.
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#include <gio/gio.h>
#include <gtk/gtk.h>

#define POINT "phosh-quick-setting-widget"
#define PHOC "sm.puri.phoc"
#define MAXIMIZE "auto-maximize"
#define WM "org.gnome.desktop.wm.preferences"
#define BUTTONS "button-layout"

#define LATTE_TYPE_WINDOWS (latte_windows_get_type ())
G_DECLARE_FINAL_TYPE (LatteWindows, latte_windows, LATTE, WINDOWS, GtkButton)

struct _LatteWindows {
  GtkButton  parent;
  GSettings *phoc;
  GSettings *wm;
};
G_DEFINE_DYNAMIC_TYPE (LatteWindows, latte_windows, GTK_TYPE_BUTTON)


static GSettings *
open_settings (const char *id, const char *key)
{
  GSettingsSchemaSource *source = g_settings_schema_source_get_default ();
  g_autoptr (GSettingsSchema) schema = source ? g_settings_schema_source_lookup (source, id, TRUE) : NULL;

  return schema && g_settings_schema_has_key (schema, key) ? g_settings_new (id) : NULL;
}


static void
set_buttons (LatteWindows *self, const char *layout)
{
  g_autofree char *now = self->wm ? g_settings_get_string (self->wm, BUTTONS) : NULL;

  if (now && !g_str_equal (now, layout))
    g_settings_set_string (self->wm, BUTTONS, layout);
}


/* Phosh clears the title bar buttons whenever it starts, and then a dialog has no way to close */
static void
keep_close_button (LatteWindows *self)
{
  g_autofree char *now = g_settings_get_string (self->wm, BUTTONS);

  if (g_str_equal (now, "appmenu:"))
    set_buttons (self, "appmenu:close");
}


/* Blue when on, as Phosh's own tiles */
static void
show_state (LatteWindows *self)
{
  GtkStyleContext *style = gtk_widget_get_style_context (GTK_WIDGET (self));

  if (g_settings_get_boolean (self->phoc, MAXIMIZE))
    gtk_style_context_remove_class (style, "phosh-qs-active");
  else
    gtk_style_context_add_class (style, "phosh-qs-active");
}


static void
on_clicked (LatteWindows *self)
{
  gboolean floating;

  if (!self->phoc)
    return;
  floating = g_settings_get_boolean (self->phoc, MAXIMIZE);  /* the state to switch to */
  set_buttons (self, floating ? "appmenu:maximize,close" : "appmenu:close");
  g_settings_set_boolean (self->phoc, MAXIMIZE, !floating);
}


static void
latte_windows_dispose (GObject *object)
{
  LatteWindows *self = LATTE_WINDOWS (object);

  g_clear_object (&self->phoc);
  g_clear_object (&self->wm);
  G_OBJECT_CLASS (latte_windows_parent_class)->dispose (object);
}


static void
latte_windows_class_init (LatteWindowsClass *klass)
{
  G_OBJECT_CLASS (klass)->dispose = latte_windows_dispose;
}


static void
latte_windows_class_finalize (LatteWindowsClass *klass)
{
}


static void
latte_windows_init (LatteWindows *self)
{
  GtkWidget *box = gtk_box_new (GTK_ORIENTATION_HORIZONTAL, 6);
  GtkWidget *label = gtk_label_new ("Окна");

  gtk_box_pack_start (GTK_BOX (box), gtk_image_new_from_icon_name ("focus-windows-symbolic", GTK_ICON_SIZE_BUTTON), FALSE, FALSE, 0);
  gtk_label_set_ellipsize (GTK_LABEL (label), PANGO_ELLIPSIZE_END);
  gtk_box_pack_start (GTK_BOX (box), label, FALSE, FALSE, 0);
  gtk_container_add (GTK_CONTAINER (self), box);
  gtk_widget_set_can_focus (GTK_WIDGET (self), FALSE);
  gtk_widget_show_all (GTK_WIDGET (self));

  self->phoc = open_settings (PHOC, MAXIMIZE);
  if (self->phoc) {
    g_signal_connect_object (self->phoc, "changed::" MAXIMIZE, G_CALLBACK (show_state), self, G_CONNECT_SWAPPED);
    show_state (self);
  }
  self->wm = open_settings (WM, BUTTONS);
  if (self->wm) {
    g_signal_connect_object (self->wm, "changed::" BUTTONS, G_CALLBACK (keep_close_button), self, G_CONNECT_SWAPPED);
    keep_close_button (self);
  }
  g_signal_connect (self, "clicked", G_CALLBACK (on_clicked), NULL);
}


char **g_io_phosh_plugin_latte_windows_query (void);

void
g_io_module_load (GIOModule *module)
{
  g_type_module_use (G_TYPE_MODULE (module));
  latte_windows_register_type (G_TYPE_MODULE (module));
  g_io_extension_point_implement (POINT, LATTE_TYPE_WINDOWS, "latte-windows", 10);
}


void
g_io_module_unload (GIOModule *module)
{
}


char **
g_io_phosh_plugin_latte_windows_query (void)
{
  char *points[] = { POINT, NULL };

  return g_strdupv (points);
}
