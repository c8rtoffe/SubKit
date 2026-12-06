"""Rich-powered terminal UI for SubKit launcher."""

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

ACCENT = "#0A84FF"
MUTED = "#98989D"


def render_banner(url: str = "http://127.0.0.1:5000") -> None:
    """Render the SubKit startup banner matching the web app theme."""
    console = Console()

    header = Text()
    header.append("SubKit", style="bold white")
    header.append("  —  ", style=MUTED)
    header.append("MKV & SRT Subtitle Tool", style=MUTED)

    info = Table.grid(padding=(0, 2))
    info.add_column(style=f"bold {MUTED}", no_wrap=True)
    info.add_column(style="white")

    url_text = Text(url, style=f"bold underline {ACCENT}")
    url_text.stylize(f"link {url}")

    info.add_row("URL", url_text)
    info.add_row("Engine", "Direct Disk Read  •  ASS Cleanup  •  Sinhala AI")
    info.add_row("Stop", Text("Press Ctrl+C or close this window", style=MUTED))

    panel = Panel(
        info,
        title=header,
        title_align="left",
        border_style=ACCENT,
        box=box.ROUNDED,
        padding=(1, 2),
        expand=False,
    )

    console.print()
    console.print(panel)
    console.print()


if __name__ == "__main__":
    render_banner()
