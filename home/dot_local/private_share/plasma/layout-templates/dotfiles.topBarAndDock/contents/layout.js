// Managed by chezmoi: edit home/dot_local/private_share/plasma/layout-templates/
// dotfiles.topBarAndDock in the dotfiles repo, not ~/.local/share.
//
// Top bar and bottom dock. Edit Mode > Add Panel > "Top Bar and Dock" adds both
// to the screen you're on. plasma-panels-apply runs this file once per screen,
// with targetScreen set, to rebuild the panels on every screen.

var onScreen = typeof targetScreen === "number" ? targetScreen : -1;

function place(panel, location) {
    if (onScreen >= 0) {
        panel.screen = onScreen;
    }
    panel.location = location;
    panel.floating = true;
    panel.opacity = "translucent";
}

// Top bar: launcher, global menu, clock in the center, system tray.
var bar = new Panel;
place(bar, "top");
bar.height = 32;
bar.lengthMode = "fill";
bar.alignment = "left";
bar.hiding = "none";

var launcher = bar.addWidget("org.kde.plasma.kickoff");
// A global shortcut can belong to one launcher only: the first screen's.
if (onScreen === 0) {
    launcher.globalShortcut = "Alt+F1";
}
bar.addWidget("org.kde.plasma.appmenu");
bar.addWidget("org.kde.plasma.panelspacer");

var clock = bar.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("autoFontAndSize", false);
clock.writeConfig("fontFamily", "CaskaydiaCove Nerd Font");
clock.writeConfig("fontSize", 16);
clock.writeConfig("fontStyleName", "Bold");
clock.writeConfig("fontWeight", 700);
clock.writeConfig("boldText", true);
clock.writeConfig("dateDisplayFormat", "BesideTime");
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "d MMMM · ");
clock.writeConfig("use24hFormat", 0);
clock.writeConfig("firstDayOfWeek", 1);

bar.addWidget("org.kde.plasma.panelspacer");

var tray = bar.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("reverseIconOrder", true);
tray.writeConfig("extraItems", [
    "org.kde.kdeconnect", "org.kde.plasma.vault", "org.kde.plasma.cameraindicator",
    "org.kde.plasma.devicenotifier", "org.kde.plasma.manage-inputmethod",
    "org.kde.plasma.mediacontroller", "org.kde.plasma.keyboardlayout",
    "org.kde.plasma.printmanager", "org.kde.plasma.keyboardindicator",
    "org.kde.plasma.weather", "org.kde.kscreen", "org.kde.plasma.dwellclicker",
    "org.kde.plasma.addons.katesessions", "org.kde.plasma.volume",
    "org.kde.plasma.bluetooth", "org.kde.plasma.brightness",
    "org.kde.plasma.networkmanagement", "org.kde.plasma.battery",
    "org.kde.plasma.clipboard", "org.kde.plasma.notifications"
]);
tray.writeConfig("shownItems", [
    "org.kde.plasma.volume", "org.kde.plasma.bluetooth", "org.kde.plasma.brightness",
    "org.kde.plasma.networkmanagement", "org.kde.plasma.battery",
    "org.kde.plasma.clipboard", "org.kde.plasma.notifications"
]);
tray.writeConfig("hiddenItems", [
    "com.bitwarden.desktop", "bitwarden-app", "org.kde.plasma.addons.katesessions",
    "tray-icon tray app rustdesk", "Discover Notifier_org.kde.DiscoverNotifier",
    "Xwayland Video Bridge"
]);

// The battery's "Show percentage" can't be set here: the tray creates its
// widgets only after this script ends. plasma-panels-apply sets it afterwards.

// Bottom dock: icon-only task manager, hides when a window overlaps it.
var dock = new Panel;
place(dock, "bottom");
dock.height = 68;
dock.lengthMode = "fit";
dock.alignment = "center";
dock.hiding = "dodgewindows";
dock.addWidget("org.kde.plasma.icontasks");
