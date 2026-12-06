"""Rich-powered terminal UI for SubKit launcher."""

import sys

from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

ACCENT = "#0A84FF"
MUTED = "#98989D"
BORDER = "#3A3A3C"


def render_banner(url: str = "http://127.0.0.1:5000") -> None:
    """Render the SubKit startup card matching the Apple-inspired web theme."""
    console = Console()

    title = Text()
    title.append(" CC ", style=f"bold white on {ACCENT}")
    title.append("  SubKit", style="bold white")
    title.append("  ·  ", style=MUTED)
    title.append("MKV & SRT Subtitle Tool", style=MUTED)

    url_text = Text(url, style=f"bold underline {ACCENT}")
    url_text.stylize(f"link {url}")

    grid = Table.grid(padding=(0, 3))
    grid.add_column(style=f"bold {MUTED}", no_wrap=True)
    grid.add_column(style="white")

    grid.add_row("Local URL", url_text)
    grid.add_row("Features", "Direct Disk Read  ·  ASS Cleanup  ·  Sinhala AI")
    grid.add_row("Security", "Localhost-Only  ·  Windows DPAPI Vault")
    grid.add_row("Controls", Text("Press Ctrl+C or close this window to stop", style=MUTED))

    body = Group(
        title,
        Rule(style=BORDER),
        grid,
    )

    panel = Panel(
        body,
        border_style=ACCENT,
        box=box.ROUNDED,
        padding=(1, 3),
        subtitle=Text("Local Server", style=MUTED),
        subtitle_align="right",
        expand=False,
    )

    console.print()
    console.print(panel)
    console.print()


if __name__ == "__main__":
    target_url = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].strip() else "http://127.0.0.1:5000"
    render_banner(target_url)
