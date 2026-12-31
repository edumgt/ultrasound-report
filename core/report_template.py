from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


class ReportRenderer:
    def __init__(self, template_dir: str | Path, template_name: str = 'report_generic.j2'):
        self.template_dir = Path(template_dir)
        self.default_template_name = template_name
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def choose_template(self, structured: Dict[str, Any], template_name: str | None = None) -> str:
        if template_name:
            return template_name
        domain = structured.get('domain', 'generic')
        if domain == 'thyroid':
            return 'report_thyroid.j2'
        if domain == 'abdomen':
            return 'report_abdomen.j2'
        return self.default_template_name

    def render(self, structured: dict, cleaned_text: str, template_name: str | None = None) -> str:
        tpl = self.env.get_template(self.choose_template(structured, template_name))
        return tpl.render(structured=structured, cleaned_text=cleaned_text).strip()

    def render_fhir(self, structured: Dict[str, Any], cleaned_text: str, report_status: str = 'draft') -> Dict[str, Any]:
        # FHIR의 final은 책임자가 확인한 보고서라는 뜻이므로 확정된 세션에만 쓴다.
        is_final = report_status == 'final'
        return {
            'resourceType': 'DiagnosticReport',
            'status': 'final' if is_final else 'partial',
            'code': {'text': 'Ultrasound report'},
            'conclusion': structured.get('impression') or cleaned_text,
            'presentedForm': [
                {
                    'contentType': 'text/plain; charset=utf-8',
                    'data': base64.b64encode(cleaned_text.encode('utf-8')).decode('ascii'),
                },
            ],
            'contained': [
                {
                    'resourceType': 'Observation',
                    'id': 'structured',
                    'status': 'final' if is_final else 'preliminary',
                    'code': {'text': 'Structured ultrasound findings'},
                    'valueString': json.dumps(structured, ensure_ascii=False),
                },
            ],
            'result': [{'reference': '#structured'}],
        }

    def render_pdf(self, structured: Dict[str, Any], cleaned_text: str, output_path: str | Path, template_name: str | None = None) -> str:
        output_path = str(output_path)
        doc = SimpleDocTemplate(output_path, pagesize=A4)
        styles = getSampleStyleSheet()
        report_text = self.render(structured=structured, cleaned_text=cleaned_text, template_name=template_name)
        story = []
        for block in report_text.split('\n\n'):
            story.append(Paragraph(block.replace('\n', '<br/>'), styles['BodyText']))
            story.append(Spacer(1, 12))
        doc.build(story)
        return output_path
