# -*- coding: utf-8 -*-

"""
Módulo da View do Dashboard

Esta view é a tela inicial da aplicação, projetada para exibir
informações resumidas e de acesso rápido, como estatísticas chave.
"""

import logging
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QGroupBox
)
from PySide6.QtGui import QFont
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.utils.signal_manager import SignalManager
from app.utils.icon_manager import IconManager

class DashboardView(QWidget):
    """
    Widget que representa a tela de Dashboard.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        self.icon_manager = IconManager()
        self.setObjectName("DashboardView")
        self.setup_ui()
        # --- CORREÇÃO ---
        # Renomeado para corresponder à chamada em main_window.py
        self.load_stats()
        
        # --- CORREÇÃO ---
        # Conectado ao método com o nome correto
        SignalManager().families_updated.connect(self.load_stats)
        SignalManager().theme_updated.connect(self.apply_styles)
        
        logging.info("DashboardView inicializada.")

    def setup_ui(self):
        """
        Configura os widgets e o layout da view.
        """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.title_label = QLabel("Dashboard Principal")
        main_layout.addWidget(self.title_label)
        
        stats_group = QGroupBox("Visão Geral")
        stats_layout = QGridLayout(stats_group)
        stats_layout.setSpacing(20)
        
        self.card1 = self.create_stat_card("Famílias Cadastradas", "0", "Gestão de Famílias")
        self.card2 = self.create_stat_card("Primeira Infância (0-6)", "0", "Primeira Infância")
        self.card3 = self.create_stat_card("Total de Acompanhamentos", "0", "Acompanhamentos")
        self.card4 = self.create_stat_card("Acomps. no Mês", "0", "Acomps. no Mês")
        
        stats_layout.addWidget(self.card1, 0, 0)
        stats_layout.addWidget(self.card2, 0, 1)
        stats_layout.addWidget(self.card3, 1, 0)
        stats_layout.addWidget(self.card4, 1, 1)
        
        main_layout.addWidget(stats_group)
        main_layout.addStretch()
        
        self.apply_styles()

    def apply_styles(self):
        """Aplica e reaplica os estilos da view."""
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet(f"color: {self.config.get_theme_color('primary_color')};")
        
        self.style_stat_card(self.card1, "Gestão de Famílias")
        self.style_stat_card(self.card2, "Primeira Infância")
        self.style_stat_card(self.card3, "Acompanhamentos")
        self.style_stat_card(self.card4, "Acomps. no Mês")

    def create_stat_card(self, title: str, value: str, icon_name: str) -> QWidget:
        """
        Cria a estrutura de um widget de cartão para exibir uma estatística.
        """
        card_widget = QWidget()
        card_widget.setObjectName(f"card_{icon_name.replace(' ', '_')}")
        
        main_layout = QHBoxLayout(card_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        icon_label = QLabel()
        icon_label.setObjectName("icon_label")
        icon_label.setFixedSize(48, 48)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(0)
        text_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        value_label = QLabel(value)
        value_label.setObjectName("value_label")

        title_label = QLabel(title)
        title_label.setObjectName("title_label")
        
        text_layout.addWidget(value_label)
        text_layout.addWidget(title_label)
        
        main_layout.addWidget(icon_label)
        main_layout.addLayout(text_layout)
        
        return card_widget

    def style_stat_card(self, card_widget: QWidget, icon_name: str):
        """Aplica o estilo a um cartão de estatística de forma mais robusta."""
        primary_color = self.config.get_theme_color('primary_color')
        border_color = self.config.get_theme_color('border_color')
        text_dark = self.config.get_theme_color('text_color_dark')
        text_light = self.config.get_theme_color('text_color_light')
        
        icon = self.icon_manager.get_icon(icon_name, color=primary_color)
        icon_label = card_widget.findChild(QLabel, "icon_label")
        if icon_label:
            icon_label.setPixmap(icon.pixmap(QSize(40, 40)))

        # Define as fontes programaticamente
        value_label = card_widget.findChild(QLabel, "value_label")
        if value_label:
            value_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_title', 28)))
            value_font.setBold(True)
            value_label.setFont(value_font)

        title_label = card_widget.findChild(QLabel, "title_label")
        if title_label:
            title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_normal', 13)))
            title_label.setFont(title_font)

        # Aplica um único stylesheet ao widget pai (o cartão) usando seletores de nome de objeto
        card_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {text_light};
                border: 1px solid {border_color};
                border-radius: 8px;
            }}
            QLabel#icon_label, QLabel#value_label, QLabel#title_label {{
                border: none;
                background: transparent;
            }}
            QLabel#value_label {{
                color: {text_dark};
            }}
            QLabel#title_label {{
                color: {text_dark}; 
                opacity: 0.7; /* Efeito de cor secundária */
            }}
        """)

    # --- CORREÇÃO ---
    # Método renomeado para 'load_stats' para consistência
    def load_stats(self):
        """
        Busca os dados mais recentes do banco de dados e atualiza o dashboard.
        """
        logging.info("Atualizando dados do dashboard...")
        stats = self.db_manager.get_dashboard_stats()
        
        self.card1.findChild(QLabel, "value_label").setText(str(stats.get('total_families', 0)))
        self.card2.findChild(QLabel, "value_label").setText(str(stats.get('first_childhood_count', 0)))
        self.card3.findChild(QLabel, "value_label").setText(str(stats.get('total_follow_ups', 0)))
        self.card4.findChild(QLabel, "value_label").setText(str(stats.get('follow_ups_last_month', 0)))
