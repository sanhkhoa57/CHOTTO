"""Model ngữ nghĩa đọc nội dung trang (Tầng 4, tín hiệu SB_SEMANTIC)."""
from .page_text import TEXT_VERSION, build_text, model_input
from .runtime import Head, SemanticModel, get_model, load, set_model

__all__ = ["TEXT_VERSION", "Head", "SemanticModel", "build_text", "get_model", "load", "model_input", "set_model"]
