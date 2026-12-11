"""The look of Code Quest: one Qt style-sheet built fron the colours in settings."""
import settings as cfg
from PyQt5.QtGui import QColor, QFont, QPalette
from PyQt5.QtWidgets import QApplication, QWidget


def apply_theme(app: QApplication) -> None:
    """Style-sheet for the widgets, palette for what stylesheets cannot reach (link colors)."""
    palette = app.palette()
    palette.setColor(QPalette.Link, QColor(cfg.BLUE))
    palette.setColor(QPalette.LinkVisited, QColor(cfg.BLUE))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet())
    
    
def code_font(point_size: int = 12) -> QFont:
    """Consolas, or any fixed-width font where Consolas is not installed."""
    font = QFont("Consolas", point_size)
    font.setStyleHint(QFont.Monospace)
    return font


def repolish(widget: QWidget) -> None:
    """Re-apply the style-sheet after a dynamic property such as "state" changes."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    

def stylesheet() -> str:
    return f"""
    QWidget {{ background: {cfg.BG}; color: {cfg.TEXT}; font-size: 11pt; }}
    QLabel#title {{ color: {cfg.GREEN}; font-size: 26pt; font-family: Consolas, monospace; }}
    QLabel#heading {{ color: {cfg.GREEN}; font-size: 18pt; }}
    QLabel#dim {{ color: {cfg.DIM}; }}
    QLabel#blurb {{ color: {cfg.BLUE}; }}
    QLabel#prompt {{ color: {cfg.GREEN}; font-family: Consolas, monospace; font-size: 13pt; }}
    QLabel#big {{ color: {cfg.YELLOW} }}; font-size: 40pt; font-family: Consolas, monospace; }}
    QLabel#hud {{ color: {cfg.YELLOW}; font-family: Consolas, monospace; font-size: 14pt; }}
    QLabel#table {{ font-family: Consolas, monospace; font-size: 14pt; }}
    PauseOverlay QLabel {{ background: transparent; }}
    QLineEdit[state=wront] {{ border-color: {cfg.RED}; }}
    QLabel[state="right"] {{ color: {cfg.GREEN}; }}
    QLabel[state="wrong"] {{ color: {cfg.RED}; }}
    QListWidget {{ background: {cfg.PANEL}; border: 1px solid {cfg.BORDER}; border-radius: 6px;
                   padding: 6px; font-size: 14pt; outline: none; }}
    QListWidget::item {{ padding: 6px; }}
    QListWidget::item:selected {{ background: {cfg.BORDER}; color: {cfg.GREEN}; }}
    QListWidget::item:disabled {{ color: {cfg.DIM}; }}
    QTextBrowser {{ background: {cfg.PANEL}; border: 1px solid {cfg.BORDER}; border-radius: 6px;
                    padding: 8px; font-size: 12pt; }}
    QLineEdit {{ background: {cfg.PANEL}; border: 1px solid {cfg.BORDER}; border-radius: 6px;
                 padding: 6px; font-size: 13pt; }}
    QLineEdit:focus {{ border-color: {cfg.GREEN}; }}
    QPushButton {{ background: {cfg.PANEL}; border: 2px solid {cfg.BORDER}; border-radius: 6px;
                   padding: 6px 14px; text-align: left; }}
    QPushButton:hover, QPushButton:focus {{ border-color: {cfg.GREEN}; color: {cfg.GREEN}; }}
    QPushButton:disabled {{ color: {cfg.DIM}; border-color: {cfg.PANEL}; }}
    QPushButton[state="right"] {{ border-color: {cfg.GREEN}; color: {cfg.GREEN}; }}
    QPushButton[state="wrong"] {{ border-color: {cfg.RED}; color: {cfg.RED}; }}
    QProgressBar {{ background: {cfg.PANEL}; border: none; border-radius: 3px; max-height: 6px; }}
    QProgressBar::chunk {{ background: {cfg.GREEN}; border-radius: 3px; }}
    """