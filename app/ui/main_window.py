# -*- coding: utf-8 -*-

"""
Módulo da Janela Principal (MainWindow) - Corrigido e Refatorado
"""

import logging
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QListWidget, QListWidgetItem, QLabel, QFrame,
    QPushButton, QApplication, QStatusBar
)
from app.utils.config_manager import ConfigManager
from app.utils.icon_manager import IconManager
from app.utils.signal_manager import SignalManager
from app.core.firebase_service import FirebaseSyncService
from app.ui.views.dashboard_view import DashboardView
from app.ui.views.family_management_view import FamilyManagementView
from app.ui.views.follow_up_view import FollowUpView
from app.ui.views.social_programs_view import SocialProgramsView
from app.ui.views.settings_view import SettingsView
from app.ui.views.reports_view import ReportsView
from app.ui.views.search_view import SearchView
from app.ui.views.first_childhood_view import FirstChildhoodView
from app.ui.views.cadunico_view import CadUnicoView

class MainWindow(QMainWindow):
    """
    Janela principal da aplicação.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.icon_manager = IconManager()
        self.setWindowTitle("SGS - Sistema de Gestão Social")
        self.setGeometry(100, 100, 1400, 900)
        self.setMinimumSize(1200, 800)

        # O serviço do Firebase é obtido aqui, como um singleton
        self.firebase_service = FirebaseSyncService()

        self.setup_ui()
        self.apply_dynamic_styles()
        
        self.setup_firebase_integration()

        SignalManager().theme_updated.connect(self.on_theme_updated)
        logging.info("MainWindow inicializada e UI configurada.")

    def setup_ui(self):
        """
        Configura os widgets e layouts da janela principal.
        """
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.nav_panel = self.create_navigation_panel()
        self.nav_panel.setFixedWidth(260)
        main_layout.addWidget(self.nav_panel)

        self.stacked_widget = QStackedWidget()
        main_layout.addWidget(self.stacked_widget)

        self.dashboard_view = DashboardView(self.config)
        self.family_view = FamilyManagementView(self.config)
        self.first_childhood_view = FirstChildhoodView(self.config)
        self.social_programs_view = SocialProgramsView(self.config)
        self.follow_up_view = FollowUpView(self.config)
        self.search_view = SearchView(self.config)
        self.cadunico_view = CadUnicoView(self.config)
        self.reports_view = ReportsView(self.config)
        self.settings_view = SettingsView(self.config)

        self.stacked_widget.addWidget(self.dashboard_view)
        self.stacked_widget.addWidget(self.family_view)
        self.stacked_widget.addWidget(self.first_childhood_view)
        self.stacked_widget.addWidget(self.social_programs_view)
        self.stacked_widget.addWidget(self.follow_up_view)
        self.stacked_widget.addWidget(self.search_view)
        self.stacked_widget.addWidget(self.cadunico_view)
        self.stacked_widget.addWidget(self.reports_view)
        self.stacked_widget.addWidget(self.settings_view)

        central_widget = QWidget()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_indicator = QLabel("●")
        self.status_label = QLabel("Verificando conexão...")
        self.status_bar.addPermanentWidget(self.status_indicator)
        self.status_bar.addPermanentWidget(self.status_label)
        self.update_status_bar(False, "Offline")

        self.nav_list.currentRowChanged.connect(self.switch_view)
        self.nav_list.setCurrentRow(0)

    def setup_firebase_integration(self):
        """
        Configura a integração com o Firebase, conectando os sinais da UI
        aos slots do serviço singleton.
        """
        # Conecta os sinais do serviço aos métodos (slots) desta janela
        self.firebase_service.connection_status_changed.connect(self.update_status_bar)
        SignalManager().data_synced.connect(self.refresh_all_views)

        # --- INÍCIO DA CORREÇÃO ---
        # Solicita ao serviço que reenvie seu status atual para garantir que
        # a UI seja atualizada corretamente na inicialização.
        self.firebase_service.resend_connection_status()
        # --- FIM DA CORREÇÃO ---

    def update_status_bar(self, is_connected, message):
        """Atualiza a cor e o texto do indicador de status da conexão."""
        if is_connected:
            self.status_indicator.setStyleSheet("color: #22C55E;") # Verde
            self.status_label.setText("Online")
        else:
            self.status_indicator.setStyleSheet("color: #EF4444;") # Vermelho
            self.status_label.setText(f"Offline")

    def refresh_all_views(self):
        """Recarrega os dados em todas as views relevantes."""
        logging.info("Sinal 'data_synced' recebido. Atualizando todas as views...")
        self.dashboard_view.load_stats()
        self.family_view.load_families_to_table()
        self.first_childhood_view.load_children_to_table()
        self.social_programs_view.load_programs_to_table()
        self.follow_up_view.load_families_to_table()
        self.cadunico_view.load_individuals_to_table()
        
    def create_navigation_panel(self):
        """
        Cria o painel de navegação lateral.
        """
        nav_widget = QWidget()
        nav_layout = QVBoxLayout(nav_widget)
        nav_layout.setContentsMargins(10, 10, 10, 10)
        nav_layout.setSpacing(10)
        
        title_label = QLabel("SGS")
        title_label.setObjectName("title_label")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_layout.addWidget(title_label)
        
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        nav_layout.addWidget(line)

        self.nav_list = QListWidget()
        self.nav_list.setSpacing(4)
        self.nav_list.setIconSize(QSize(22, 22))
        
        self.nav_list.setSizeAdjustPolicy(QListWidget.SizeAdjustPolicy.AdjustToContents)
        self.nav_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        nav_layout.addWidget(self.nav_list)

        self.view_map = {
            "Dashboard": 0, "Gestão de Famílias": 1, "Primeira Infância": 2,
            "Programas Sociais": 3, "Acompanhamentos": 4, "Buscar": 5,
            "CadÚnico": 6, "Relatórios": 7, "Configurações": 8
        }
        
        for text in self.view_map.keys():
            icon = self.icon_manager.get_icon(text)
            self.add_nav_item(text, icon)
        
        nav_layout.addStretch()

        dev_label = QLabel("Desenvolvedor: Juvenal Culino")
        dev_label.setObjectName("dev_label")
        nav_layout.addWidget(dev_label)

        self.exit_button = QPushButton(" Sair")
        self.exit_button.setIcon(self.icon_manager.get_icon("Sair"))
        self.exit_button.setIconSize(QSize(18, 18))
        self.exit_button.clicked.connect(self.close)
        nav_layout.addWidget(self.exit_button)

        return nav_widget

    def add_nav_item(self, text, icon=None):
        """ Adiciona um item à lista de navegação. """
        item = QListWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        item.setSizeHint(QSize(40, 38))
        if icon:
            item.setIcon(icon)
        self.nav_list.addItem(item)
    
    def switch_view(self, row):
        """ Alterna a view exibida no QStackedWidget. """
        item_text = self.nav_list.item(row).text()
        view_index = self.view_map.get(item_text, -1)
        if view_index != -1:
            self.stacked_widget.setCurrentIndex(view_index)

    def on_theme_updated(self):
        """Recarrega a configuração e reaplica os estilos em toda a aplicação."""
        logging.info("Tema atualizado, reaplicando estilos...")
        self.config._load_config() 
        QApplication.instance().load_stylesheet()
        self.apply_dynamic_styles()
    
    def apply_dynamic_styles(self):
        """
        Aplica os estilos que dependem de configurações dinâmicas.
        """
        bg_panel = "#F3F4F6"
        border_color = "#E5E7EB"
        primary_color = "#4F46E5"
        text_primary = "#1F2937"
        text_secondary = "#6B7280"
        hover_bg_color = "#E5E7EB"
        error_color = "#DC2626"
        
        font_family = self.config.get_font_config('family')
        
        title_label = self.nav_panel.findChild(QLabel, "title_label")
        if title_label:
            title_font = QFont(font_family, int(self.config.get_font_config('size_title', 28)))
            title_font.setBold(True)
            title_label.setFont(title_font)
        
        dev_label = self.nav_panel.findChild(QLabel, "dev_label")
        if dev_label:
            dev_font = QFont(font_family, int(self.config.get_font_config('size_small', 10)))
            dev_label.setFont(dev_font)

        for i in range(self.nav_list.count()):
            item = self.nav_list.item(i)
            item.setFont(QFont(font_family, int(self.config.get_font_config('size_normal', 13))))

        self.nav_panel.setStyleSheet(f"background-color: {bg_panel}; border-right: 1px solid {border_color};")
        title_label.setStyleSheet(f"color: {primary_color}; border: none; padding: 5px;")
        self.nav_panel.findChild(QFrame).setStyleSheet(f"background-color: {border_color};")
        
        self.nav_list.setStyleSheet(f"""
            QListWidget {{ 
                border: none; 
                background-color: {bg_panel}; 
            }}
            QListWidget::item {{ 
                color: {text_primary};
                border-radius: 6px;
                padding: 5px;
            }}
            QListWidget::item:hover {{ 
                background-color: {hover_bg_color}; 
            }}
            QListWidget::item:selected {{ 
                background-color: {primary_color}; 
                color: #FFFFFF;
            }}
        """)
        
        if dev_label:
            dev_label.setStyleSheet(f"color: {text_secondary}; margin-top: 10px; border: none;")
            
        self.exit_button.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {text_secondary};
                border: none;
                padding: 8px;
                border-radius: 6px;
                text-align: left;
                padding-left: 10px;
            }}
            QPushButton:hover {{
                background-color: {error_color};
                color: #FFFFFF;
            }}
        """)

    def closeEvent(self, event):
        """
        Evento chamado quando a janela está prestes a ser fechada.
        """
        logging.info("Fechando a MainWindow.")
        event.accept()
