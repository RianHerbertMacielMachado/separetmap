"""Funções auxiliares de configuração, paths e integração com o sistema."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import subprocess
import sys


THEME_COLOR_MAP: dict[str, str] = {
    "Cyan": "bright_cyan",
    "Verde": "green",
    "Magenta": "magenta",
}


@dataclass(slots=True)
class Config:
    """Modelo de configuração persistente da aplicação.

    Attributes:
        operation_mode: Define se os arquivos serão copiados ou movidos.
        duplicate_handling: Estratégia para arquivos duplicados.
        include_subfolders: Indica se subpastas serão escaneadas.
        auto_generate_report: Define se um relatório textual será salvo.
        theme_name: Nome do tema visual.
        last_report_path: Caminho do último relatório salvo.
    """

    operation_mode: str = "Copiar"
    duplicate_handling: str = "Renomear com sufixo"
    include_subfolders: bool = True
    auto_generate_report: bool = True
    theme_name: str = "Cyan"
    last_report_path: str = ""

    @property
    def accent_color(self) -> str:
        """Retorna a cor principal derivada do tema.

        Returns:
            str: Nome de cor reconhecido pelo Rich.
        """
        return THEME_COLOR_MAP.get(self.theme_name, "bright_cyan")

    @classmethod
    def load(cls, config_path: Path) -> "Config":
        """Carrega a configuração salva em disco.

        Args:
            config_path: Arquivo JSON de configuração.

        Returns:
            Config: Instância carregada ou padrão.
        """
        if not config_path.exists():
            config = cls()
            config.save(config_path)
            return config

        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()

        return cls(
            operation_mode=str(data.get("operation_mode", "Copiar")),
            duplicate_handling=str(
                data.get("duplicate_handling", "Renomear com sufixo")
            ),
            include_subfolders=bool(data.get("include_subfolders", True)),
            auto_generate_report=bool(data.get("auto_generate_report", True)),
            theme_name=str(data.get("theme_name", "Cyan")),
            last_report_path=str(data.get("last_report_path", "")),
        )

    def save(self, config_path: Path) -> None:
        """Salva a configuração em disco.

        Args:
            config_path: Arquivo JSON de configuração.

        Raises:
            RuntimeError: Se ocorrer falha de escrita.
        """
        try:
            config_path.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=4),
                encoding="utf-8",
            )
        except OSError as exc:
            raise RuntimeError("Não foi possível salvar o arquivo config.json.") from exc


def validate_source_directory(path: Path) -> Path:
    """Valida uma pasta de origem existente.

    Args:
        path: Caminho a ser validado.

    Returns:
        Path: Caminho resolvido.

    Raises:
        FileNotFoundError: Se a pasta não existir.
        NotADirectoryError: Se não for uma pasta.
    """
    resolved_path = path.expanduser().resolve()
    if not resolved_path.exists():
        raise FileNotFoundError("A pasta de origem não existe.")
    if not resolved_path.is_dir():
        raise NotADirectoryError("O caminho informado para origem não é uma pasta.")
    return resolved_path


def ensure_directory_path(path: Path, create_if_missing: bool = True) -> Path:
    """Valida ou cria a pasta de destino.

    Args:
        path: Caminho informado pelo usuário.
        create_if_missing: Se verdadeiro, cria a pasta se necessário.

    Returns:
        Path: Caminho validado.

    Raises:
        ValueError: Se o caminho estiver vazio.
        RuntimeError: Se a pasta não puder ser criada.
    """
    path_str = str(path).strip()
    if not path_str:
        raise ValueError("Informe uma pasta de destino válida.")

    resolved_path = path.expanduser().resolve()
    if resolved_path.exists() and not resolved_path.is_dir():
        raise ValueError("O destino informado existe, mas não é uma pasta.")

    if not resolved_path.exists() and create_if_missing:
        try:
            resolved_path.mkdir(parents=True, exist_ok=True)
        except PermissionError as exc:
            raise PermissionError("Permissão negada para criar a pasta de destino.") from exc
        except OSError as exc:
            raise RuntimeError("Não foi possível criar a pasta de destino.") from exc

    return resolved_path


def get_latest_report_path(last_report_path: str) -> Path | None:
    """Obtém o caminho do último relatório salvo.

    Args:
        last_report_path: Caminho persistido na configuração.

    Returns:
        Path | None: Caminho do relatório, se existir.
    """
    if not last_report_path:
        return None

    path = Path(last_report_path)
    if path.exists() and path.is_file():
        return path
    return None


def open_in_file_explorer(path: Path) -> None:
    """Abre uma pasta no explorador nativo do sistema operacional.

    Args:
        path: Diretório que será aberto.

    Raises:
        RuntimeError: Se o sistema operacional não suportar a operação.
    """
    resolved_path = path.resolve()

    if sys.platform.startswith("win"):
        import os

        os.startfile(resolved_path)  # type: ignore[attr-defined]
        return

    if sys.platform == "darwin":
        subprocess.run(["open", str(resolved_path)], check=True)
        return

    if sys.platform.startswith("linux"):
        subprocess.run(["xdg-open", str(resolved_path)], check=True)
        return

    raise RuntimeError("Seu sistema operacional não é suportado para abrir pastas automaticamente.")
