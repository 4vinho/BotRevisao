from __future__ import annotations

import json
import logging
import subprocess
import tempfile
from pathlib import Path

from openai import OpenAI


class QuestionGenerationError(Exception):
    """Raised when the question generation step fails."""


class QuestionGenerator:
    def __init__(
        self,
        backend: str,
        questions_per_subject: int,
        logger: logging.Logger,
        codex_command: str | None = None,
        codex_model: str | None = None,
        openai_api_key: str | None = None,
        openai_model: str | None = None,
    ) -> None:
        self._backend = backend
        self._questions_per_subject = questions_per_subject
        self._logger = logger
        self._codex_command = codex_command or "codex"
        self._codex_model = codex_model or "gpt-5"
        self._openai_model = openai_model or "gpt-4.1-mini"
        self._client = OpenAI(api_key=openai_api_key) if backend == "openai_api" else None

    def generate(
        self,
        discipline: str,
        topic: str,
        source_name: str,
        source_content: str,
    ) -> list[dict[str, str]]:
        prompt = self._build_prompt(discipline, topic, source_name, source_content)

        if self._backend == "codex_cli":
            return self._generate_with_codex(prompt)
        if self._backend == "openai_api":
            return self._generate_with_openai(prompt)
        raise QuestionGenerationError(f"Unsupported backend: {self._backend}")

    def build_prompt(
        self,
        discipline: str,
        topic: str,
        source_name: str,
        source_content: str,
    ) -> str:
        return self._build_prompt(discipline, topic, source_name, source_content)

    def _generate_with_openai(self, prompt: str) -> list[dict[str, str]]:
        if self._client is None:
            raise QuestionGenerationError("OpenAI client is not configured.")

        try:
            response = self._client.chat.completions.create(
                model=self._openai_model,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Voce gera perguntas de revisao em portugues brasileiro com base em material de estudo. "
                            "Responda sempre em JSON valido."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            )
        except Exception as exc:  # pragma: no cover - API exceptions vary
            raise QuestionGenerationError("OpenAI request failed.") from exc

        raw_content = response.choices[0].message.content
        if not raw_content:
            raise QuestionGenerationError("OpenAI returned an empty response.")

        try:
            parsed = json.loads(raw_content)
        except json.JSONDecodeError as exc:
            self._logger.error("Invalid JSON returned by the model: %s", raw_content)
            raise QuestionGenerationError("Invalid JSON returned by the model.") from exc

        return self._normalize_questions(parsed)

    def _generate_with_codex(self, prompt: str) -> list[dict[str, str]]:
        schema = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "questions": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "question": {"type": "string"},
                            "answer": {"type": "string"},
                            "explanation": {"type": "string"},
                        },
                        "required": ["question", "answer", "explanation"],
                    },
                }
            },
            "required": ["questions"],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            schema_path = temp_path / "schema.json"
            output_path = temp_path / "response.json"
            schema_path.write_text(json.dumps(schema, ensure_ascii=True), encoding="utf-8")

            command = [
                self._codex_command,
                "exec",
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--color",
                "never",
                "--output-schema",
                str(schema_path),
                "--output-last-message",
                str(output_path),
            ]

            if self._codex_model:
                command.extend(["--model", self._codex_model])

            command.append("-")

            try:
                completed = subprocess.run(
                    command,
                    input=prompt,
                    text=True,
                    encoding="utf-8",
                    capture_output=True,
                    check=False,
                    timeout=180,
                )
            except FileNotFoundError as exc:
                raise QuestionGenerationError(
                    f"Codex CLI command not found: {self._codex_command}"
                ) from exc
            except subprocess.TimeoutExpired as exc:
                raise QuestionGenerationError("Codex CLI request timed out.") from exc

            if completed.returncode != 0:
                self._logger.error("Codex stderr: %s", completed.stderr.strip())
                raise QuestionGenerationError("Codex CLI failed to generate questions.")

            if not output_path.exists():
                raise QuestionGenerationError("Codex CLI did not produce an output file.")

            raw_content = output_path.read_text(encoding="utf-8").strip()
            if not raw_content:
                raise QuestionGenerationError("Codex CLI returned an empty response.")

        try:
            parsed = json.loads(raw_content)
        except json.JSONDecodeError as exc:
            self._logger.error("Invalid JSON returned by Codex CLI: %s", raw_content)
            raise QuestionGenerationError("Invalid JSON returned by Codex CLI.") from exc

        return self._normalize_questions(parsed)

    def _normalize_questions(self, parsed: dict) -> list[dict[str, str]]:
        questions = parsed.get("questions")
        if not isinstance(questions, list) or not questions:
            raise QuestionGenerationError("Model response did not include a valid 'questions' list.")

        normalized: list[dict[str, str]] = []
        for item in questions:
            if not isinstance(item, dict):
                continue
            question = str(item.get("question", "")).strip()
            answer = str(item.get("answer", "")).strip()
            explanation = str(item.get("explanation", "")).strip()
            if question and answer and explanation:
                normalized.append(
                    {
                        "question": question,
                        "answer": answer,
                        "explanation": explanation,
                    }
                )

        if not normalized:
            raise QuestionGenerationError("No valid questions were returned by the model.")
        return normalized

    def _build_prompt(self, discipline: str, topic: str, source_name: str, source_content: str) -> str:
        is_toc_only = source_content.lstrip().startswith("[TOC]")
        toc_instructions = ""
        if is_toc_only:
            toc_instructions = """
Regras especificas para este caso:
1. O material abaixo e um SUMARIO, nao o corpo da aula.
2. NAO gere perguntas sobre paginas, ordem das secoes, nomes de secoes, estrutura do indice ou "o que vem depois".
3. NAO pergunte "em que pagina", "qual secao", "qual topico aparece", "o que o sumario mostra" ou equivalentes.
4. Use o assunto da aula e os topicos do sumario apenas para inferir os conceitos centrais que devem ser revisados.
5. Gere perguntas de estudo reais, como definicoes, comparacoes, aplicacoes, vantagens, diferencas, casos de uso e relacoes entre conceitos.
6. Se o sumario nao trouxer detalhe suficiente para uma resposta factual, escreva uma resposta curta do tipo "O sumario indica revisao deste conceito, mas nao detalha a resposta completa." e explique essa limitacao no comentario.
7. Prefira perguntas sobre conceitos tecnicos do tema principal da aula, e nao sobre metadados do material.
""".strip()

        return f"""
Disciplina: {discipline}
Assunto: {topic}
Fonte: {source_name}
Quantidade de perguntas: {self._questions_per_subject}

Trechos relevantes do material:
{source_content}

Tarefa:
1. Gere {self._questions_per_subject} perguntas de revisao em portugues.
2. Priorize compreensao conceitual, comparacoes, definicoes e aplicacao pratica.
3. Evite perguntas duplicadas ou vagas.
4. Baseie-se apenas no material fornecido. Se algo nao estiver claro, nao invente detalhes.
5. Para cada pergunta, forneca uma resposta curta e um comentario explicativo.
{toc_instructions}

Formato de saida:
{{
  "questions": [
    {{
      "question": "Pergunta 1",
      "answer": "Resposta 1",
      "explanation": "Comentario 1"
    }}
  ]
}}
""".strip()
