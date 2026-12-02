import sys
from pathlib import Path

# las pruebas usan los módulos de la herramienta de actualizaciones
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "herramientas" / "actualizaciones_siscom"))
