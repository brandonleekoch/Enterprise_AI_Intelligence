import argparse
from pathlib import Path

from .config import SCALES, Config
from .storage import PARTITIONS, export, generate, materialize, operational, partition
from .validate import validate
from .workflows import project, reference


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthetic OPS-1 lab")
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("generate", "validate", "reference", "benchmark", "report"):
        cmd = sub.add_parser(action)
        cmd.add_argument("root", type=Path)
        if action == "generate":
            for key, field in Config.model_fields.items():
                cmd.add_argument(
                    "--" + key.replace("_", "-"),
                    type=type(field.default),
                    default=field.default,
                    choices=list(SCALES) if key == "profile" else None,
                )
        if action == "benchmark":
            cmd.add_argument("--partition", choices=PARTITIONS)
        if action in ("reference", "benchmark"):
            cmd.add_argument("output", type=Path)
    options = vars(parser.parse_args())
    root = options.pop("root")
    action = options.pop("action")
    if action == "generate":
        generate(root, Config.model_validate(options))
    elif action == "validate":
        validate(root)
    elif action == "report":
        from .report import report

        validate(root)
        print(report(root), end="")
        return
    else:
        path = options["output"]
        if path.exists() or path.resolve().is_relative_to(root.resolve()):
            parser.error("use a new output file outside the input directory")
        with operational(root) as db:
            if action == "reference":
                project(db)
                reference(db)
                export(db, "decisions", path)
            elif options.get("partition"):
                materialize(db, path, options["partition"])
            else:
                partition(db)
                export(db, "splits", path)
    print(action, "OK", root)


if __name__ == "__main__":
    main()
