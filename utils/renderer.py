from pathlib import Path
import jinja2


def render_template(template_name: str, context: dict) -> str:
    template_dir = Path(__file__).resolve().parent.parent / "templates"
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(template_dir)),
        autoescape=False,
    )
    template = env.get_template(template_name)
    return template.render(**context)