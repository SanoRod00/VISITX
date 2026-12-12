from workpeg.ui import (
    App, Padding, Column, Row, Container, Expanded, Text, Button, Icon,
    biz_url, navigate, set_title,
    Theme, set_color_scheme, set_theme, store,
)


class HomePage(App):
    def on_mount(self):
        store.page_title = "Home"
        set_title("Home")
        # [Sano] The Live page paints the GuideLive forest theme, and set_theme
        # is app-wide, so each page puts the Studio's own theme back.
        set_theme(Theme(primary="#F2A541", primary_fg="#0B2A20", radius="12px"))
        set_color_scheme("system")

    def open_tours(self):
        navigate(biz_url("/tours"))

    def build(self):
        return Padding(
            Column(
                Column(
                    Text(f"Welcome to {store.business}", variant="heading"),
                    Text("Prepare each tour once. Every visitor gets it in "
                         "the format they choose.", variant="muted"),
                    gap=4,
                ),
                Container(
                    Row(
                        Icon("map-2", size=24),
                        Expanded(
                            Column(
                                Text("Tours", weight="semibold"),
                                Text("Review and approve each stop before "
                                     "visitors see it.",
                                     variant="caption"),
                                gap=4,
                            ),
                        ),
                        Button("Open", variant="outline-gray",
                               icon="arrow-right", icon_position="right",
                               on_click=self.open_tours),
                        align="center", gap=16,
                    ),
                    variant="card", padding=24,
                    style={"@compact": {"padding": "var(--space-md)"}},
                ),
                gap=24,
            ),
            all=24,
        )
