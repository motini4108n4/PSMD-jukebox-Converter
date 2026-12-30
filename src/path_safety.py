"""Keep generated output outside the source tree, including through links."""
from pathlib import Path

def output_inside_input(input_path, output_path):
    source=Path(input_path).resolve()
    destination=Path(output_path).resolve()
    return destination == source or source in destination.parents
