"""Command-line entry point. Each stage is a subcommand; none is implemented yet."""

import typer

app = typer.Typer(no_args_is_help=True, help=__doc__)

STAGES = {
    "inventory": "Scan the masters and record every file, size, duration and PCM hash.",
    "convert": "Convert WAV masters to AIFF in the work area and verify the PCM matches.",
    "match": "Find the original release for each track and score the match.",
    "tag": "Write tags and embed artwork into the AIFFs.",
    "organise": "File tagged AIFFs into the Label / Release hierarchy.",
    "normalise": "Hand the library copy to the normaliser; masters are never touched.",
    "review": "List everything waiting on a human decision.",
    "intake": "Run one or more new tracks through every stage above.",
}


def _stub(name: str, summary: str) -> None:
    def command() -> None:
        typer.echo(f"{name}: not implemented yet")
        raise typer.Exit(code=1)

    command.__doc__ = summary
    app.command(name=name)(command)


for _name, _summary in STAGES.items():
    _stub(_name, _summary)

if __name__ == "__main__":
    app()
