"""The chrome. Scaffold draws sign-in, the rail, Search, Workpeg AI, the
business switcher, the top bar and the phone layout; this file only fills
its slots. Add a page's NavItem here when you add its Route in main.py."""
from workpeg.ui import Shell, Outlet, Text, biz_url, set_color_scheme, store
from workpeg.ui.scaffold import Scaffold, NavItem, NavSection, NavFixed


class AppShell(Shell):

    async def on_mount(self):
        # The v2 design's colours are fixed values, so the scheme is pinned to
        # match them: light for Studio; pages/live.py switches to dark.
        set_color_scheme("light")

    def build(self):
        return Scaffold(
            NavSection(
                "Studio",
                NavItem("Tours", biz_url("/"), icon="route"),
                NavItem("New tour", biz_url("/new"), icon="plus"),
                NavItem("Impact", biz_url("/impact"), icon="chart-bar"),
            ),
            top_nav=Text(store.page_title, weight="semibold"),
            main=Outlet(),
        )
