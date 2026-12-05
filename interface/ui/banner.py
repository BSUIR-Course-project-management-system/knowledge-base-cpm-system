"""Логотип и приветствие интерфейса."""

from __future__ import annotations

from rich.console import Console

from interface.ui.console import console as default_console

LOGO = r"""[bold dodger_blue1]
                      
                  /wl  )))             
               ./$'$$l    _     _      ██╗   ███╗ ██╗   ███╗ ██████████╗
             _/╝'   $$   /$l   /$l     ██║  ████║ ██║  ████║  ╚══██╔═══╝
           ./╝'     $$ // $$ // $$     ██║ ██╔██║ ██║ ██╔██║     ██║
         ./╝'.•$l   $//   $$/   $$     ██╚██╔╝██║ ██╚██╔╝██║     ██║
       ./╝'    $$  / /  ./ /    $$     ████╔╝ ██║ ████╔╝ ██║     ██║
     ./╝'      $$ /•$$_// $$╔.  $$╔.   ███╔╝  ██║ ███╔╝  ██║     ██║
    |╝'        l$/  ld/╝  l$╝   l$╝    ╚══╝   ╚═╝ ╚══╝   ╚═╝     ╚═╝
    [/bold dodger_blue1]
        """

TAGLINE = "✿ Система поддержки управления курсовыми и дипломными проектами кафедры ✿"

HELP_HINT = (
    "? Напишите [dodger_blue1]help[/] или [dodger_blue1]?[/] для списка команд.\n"
)


def print_banner(console: Console | None = None) -> None:
    """Очистить экран и показать логотип с приветствием.

    :param console: Консоль для вывода; по умолчанию общая консоль приложения.
    """
    console = console or default_console
    console.clear()
    console.rule(style="blue")
    console.print(LOGO)
    console.print(
        f"[bold dodger_blue1]{TAGLINE}[/bold dodger_blue1]\n",
        style="frame",
    )
    console.rule(style="blue")
    console.print(HELP_HINT)
