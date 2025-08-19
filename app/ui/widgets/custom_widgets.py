# -*- coding: utf-8 -*-

"""
Módulo de Widgets Personalizados

Este módulo contém classes de widgets reutilizáveis para a aplicação,
como botões com estilos específicos e notificações do tipo 'toast'.
"""

from PySide6.QtWidgets import QPushButton, QFrame, QLabel, QVBoxLayout
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QPoint
from PySide6.QtGui import QFont

# --- Botões com Estilo ---

class PrimaryButton(QPushButton):
    """Um QPushButton com o estilo primário da aplicação."""
    def __init__(self, text, icon=None):
        super().__init__(text)
        if icon:
            self.setIcon(icon)
        self.setObjectName("PrimaryButton")

class SuccessButton(QPushButton):
    """Um QPushButton com o estilo de sucesso (verde) da aplicação."""
    def __init__(self, text, icon=None):
        super().__init__(text)
        if icon:
            self.setIcon(icon)
        self.setObjectName("SuccessButton")

class DangerButton(QPushButton):
    """Um QPushButton com o estilo de perigo (vermelho) da aplicação."""
    def __init__(self, text, icon=None):
        super().__init__(text)
        if icon:
            self.setIcon(icon)
        self.setObjectName("DangerButton")

# --- Notificação Toast ---

class ToastNotification(QFrame):
    """
    Um widget de notificação que aparece no canto da tela e desaparece
    automaticamente.
    """
    def __init__(self, parent, message, duration=3000):
        super().__init__(parent)
        self.setObjectName("ToastNotification")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFrameShadow(QFrame.Shadow.Raised)
        
        layout = QVBoxLayout(self)
        self.label = QLabel(message, self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)

        self.setup_style()
        self.show_animation()

        # Timer para fechar a notificação
        QTimer.singleShot(duration, self.close_animation)

    def setup_style(self):
        """Define o estilo da notificação."""
        self.setStyleSheet("""
            #ToastNotification {
                background-color: #1F2937; /* Cor do texto escuro */
                color: #FFFFFF;
                border-radius: 8px;
                border: 1px solid #374151;
                padding: 10px;
            }
        """)
        font = self.font()
        font.setPointSize(12)
        self.label.setFont(font)

    def show_animation(self):
        """Animação para mostrar a notificação."""
        self.adjustSize()
        start_pos = self.parent().rect().topRight()
        self.move(start_pos.x() - self.width() - 20, start_pos.y() - self.height())
        
        self.animation = QPropertyAnimation(self, b"pos")
        self.animation.setDuration(300)
        self.animation.setStartValue(self.pos())
        self.animation.setEndValue(QPoint(self.parent().width() - self.width() - 20, 20))
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.start()
        self.show()

    def close_animation(self):
        """Animação para fechar a notificação."""
        self.animation = QPropertyAnimation(self, b"windowOpacity")
        self.animation.setDuration(500)
        self.animation.setStartValue(1.0)
        self.animation.setEndValue(0.0)
        self.animation.finished.connect(self.deleteLater)
        self.animation.start()

def show_toast(parent, message):
    """Função auxiliar para criar e mostrar uma notificação toast."""
    toast = ToastNotification(parent, message)
