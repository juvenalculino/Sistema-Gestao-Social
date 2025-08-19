# -*- coding: utf-8 -*-

"""
Módulo da View de Relatórios

Esta tela permite ao usuário gerar e visualizar relatórios do sistema,
com filtros para facilitar a seleção de famílias e programas.
"""

import logging
from PySide6.QtCore import Qt, QDir
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QGroupBox, QFileDialog, QMessageBox, QLineEdit
)
from PySide6.QtGui import QFont
from PySide6.QtWebEngineWidgets import QWebEngineView
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.core.report_generator import ReportGenerator
from app.utils.signal_manager import SignalManager

class ReportsView(QWidget):
    """
    Widget que representa a tela de Relatórios.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        self.report_generator = ReportGenerator()
        self.all_families = [] # Armazena a lista completa de famílias em memória
        
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        
        SignalManager().data_synced.connect(self.load_all_data)
        self.load_all_data()
        logging.info("ReportsView inicializada.")

    def setup_ui(self):
        """ Configura a interface da view. """
        main_layout = QHBoxLayout(self)
        
        options_panel = QWidget()
        options_layout = QVBoxLayout(options_panel)
        options_panel.setFixedWidth(350)
        
        title_label = QLabel("Relatórios")
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        title_label.setFont(title_font)
        options_layout.addWidget(title_label)
        
        report_group = QGroupBox("Gerar Relatório")
        report_layout = QVBoxLayout(report_group)
        
        report_layout.addWidget(QLabel("Tipo de Relatório:"))
        self.report_type_combo = QComboBox()
        self.report_type_combo.addItems([
            "Lista Geral de Famílias",
            "Relatório Individual por Família",
            "Relatório Primeira Infância",
            "Relatório por Programa Social" # Nova opção
        ])
        report_layout.addWidget(self.report_type_combo)
        
        # Filtro para relatório individual
        self.individual_filter_group = QGroupBox("Filtro de Família")
        individual_layout = QVBoxLayout(self.individual_filter_group)
        individual_layout.addWidget(QLabel("Buscar por Nome ou CPF:"))
        self.family_search_input = QLineEdit()
        self.family_search_input.setPlaceholderText("Digite para filtrar...")
        individual_layout.addWidget(self.family_search_input)
        individual_layout.addWidget(QLabel("Selecione a Família:"))
        self.family_combo = QComboBox()
        individual_layout.addWidget(self.family_combo)
        report_layout.addWidget(self.individual_filter_group)
        
        # --- NOVO FILTRO PARA RELATÓRIO POR PROGRAMA ---
        self.program_filter_group = QGroupBox("Filtro de Programa")
        program_layout = QVBoxLayout(self.program_filter_group)
        program_layout.addWidget(QLabel("Selecione o Programa Social:"))
        self.program_combo = QComboBox()
        program_layout.addWidget(self.program_combo)
        report_layout.addWidget(self.program_filter_group)
        # --- FIM DO NOVO FILTRO ---
        
        self.generate_button = QPushButton("Gerar Relatório")
        report_layout.addWidget(self.generate_button)
        report_layout.addStretch()
        
        options_layout.addWidget(report_group)
        options_layout.addStretch()
        
        display_panel = QWidget()
        display_layout = QVBoxLayout(display_panel)
        
        self.report_view = QWebEngineView()
        self.report_view.setHtml("<p style=\"font-family: 'Inter', sans-serif; padding: 20px;\">Selecione um tipo de relatório e clique em 'Gerar Relatório' para começar.</p>")
        
        self.save_pdf_button = QPushButton("Salvar como PDF")
        self.save_pdf_button.setEnabled(False)
        
        display_layout.addWidget(self.report_view)
        display_layout.addWidget(self.save_pdf_button)
        
        main_layout.addWidget(options_panel)
        main_layout.addWidget(display_panel)

        self.toggle_filters()

    def apply_styles(self):
        """ Aplica estilos personalizados. """
        primary_color = self.config.get_theme_color('primary_color')
        text_light = self.config.get_theme_color('text_color_light')
        self.generate_button.setStyleSheet(f"background-color: {primary_color}; color: {text_light}; padding: 8px; border-radius: 5px;")
        self.save_pdf_button.setStyleSheet("padding: 8px; border-radius: 5px;")

    def connect_signals(self):
        """ Conecta os sinais dos widgets. """
        self.generate_button.clicked.connect(self.generate_report)
        self.save_pdf_button.clicked.connect(self.save_report_as_pdf)
        self.report_type_combo.currentIndexChanged.connect(self.toggle_filters)
        self.family_search_input.textChanged.connect(self.filter_families_combo)

    def load_all_data(self):
        """Carrega todos os dados necessários para os filtros dos relatórios."""
        logging.info("Recarregando dados para relatórios...")
        self.all_families = self.db_manager.get_all_families() or []
        self.populate_families_combo(self.all_families)
        self.load_programs_to_combo()

    def load_programs_to_combo(self):
        """Carrega a lista de programas sociais no ComboBox de filtro."""
        self.program_combo.clear()
        programs = self.db_manager.get_all_social_programs()
        if programs:
            for program in programs:
                self.program_combo.addItem(program['name'], userData=program['id'])

    def populate_families_combo(self, families):
        """ Preenche o ComboBox com uma lista de famílias. """
        self.family_combo.clear()
        if families:
            for family in families:
                display_text = f"{family['responsible_name']} (CPF: ...{family['responsible_cpf'][-4:]})"
                self.family_combo.addItem(display_text, userData=family['id'])
    
    def filter_families_combo(self):
        """ Filtra a lista de famílias em memória e atualiza o ComboBox. """
        search_term = self.family_search_input.text().strip().lower()
        if not search_term:
            self.populate_families_combo(self.all_families)
            return
        
        filtered_families = [
            f for f in self.all_families
            if search_term in f['responsible_name'].lower() or search_term in f['responsible_cpf']
        ]
        self.populate_families_combo(filtered_families)

    def toggle_filters(self):
        """ Mostra ou esconde os painéis de filtro com base no tipo de relatório. """
        report_type = self.report_type_combo.currentText()
        is_individual = report_type == "Relatório Individual por Família"
        is_by_program = report_type == "Relatório por Programa Social"
        
        self.individual_filter_group.setVisible(is_individual)
        self.program_filter_group.setVisible(is_by_program)
        
        if is_individual:
            self.populate_families_combo(self.all_families)

    def generate_report(self):
        """ Gera o relatório com base na seleção do usuário. """
        report_type = self.report_type_combo.currentText()
        html_content = ""

        try:
            if report_type == "Lista Geral de Famílias":
                html_content = self.report_generator.generate_general_families_report(self.all_families)
            
            elif report_type == "Relatório Individual por Família":
                family_id = self.family_combo.currentData()
                if family_id:
                    full_details = self.db_manager.get_full_family_details(family_id)
                    if full_details:
                        html_content = self.report_generator.generate_single_family_report(full_details)
                    else:
                        QMessageBox.warning(self, "Erro", f"Não foi possível encontrar os detalhes para a família com ID {family_id}.")
                        return
                else:
                    QMessageBox.warning(self, "Seleção Necessária", "Por favor, selecione uma família.")
                    return
            
            elif report_type == "Relatório Primeira Infância":
                children_data = self.db_manager.get_first_childhood_members_details()
                html_content = self.report_generator.generate_first_childhood_report(children_data)

            elif report_type == "Relatório por Programa Social":
                program_id = self.program_combo.currentData()
                program_name = self.program_combo.currentText()
                if program_id:
                    families_in_program = self.db_manager.get_families_by_program_id(program_id)
                    html_content = self.report_generator.generate_families_by_program_report(families_in_program, program_name)
                else:
                    QMessageBox.warning(self, "Seleção Necessária", "Por favor, selecione um programa social.")
                    return

            self.report_view.setHtml(html_content)
            self.save_pdf_button.setEnabled(bool(html_content))

        except Exception as e:
            logging.error(f"Erro ao gerar relatório: {e}", exc_info=True)
            QMessageBox.critical(self, "Erro", f"Ocorreu um erro inesperado ao gerar o relatório:\n{e}")
            self.save_pdf_button.setEnabled(False)


    def save_report_as_pdf(self):
        """ Salva o relatório HTML visualizado como um arquivo PDF. """
        dialog = QFileDialog(self, "Salvar Relatório como PDF", QDir.homePath(), "PDF files (*.pdf)")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix("pdf")
        
        if dialog.exec():
            filepath = dialog.selectedFiles()[0]
            self.report_view.page().printToPdf(filepath)
            QMessageBox.information(self, "Sucesso", f"Relatório salvo com sucesso em:\n{filepath}")
