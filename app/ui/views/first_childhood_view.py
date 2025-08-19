# -*- coding: utf-8 -*-

"""
Módulo da View da Primeira Infância

Esta tela exibe uma lista detalhada de todas as crianças na faixa etária
da primeira infância (0 a 6 anos) e os dados de suas famílias, com
funcionalidades de filtro, ordenação e exportação para PDF.
"""

import logging
from PySide6.QtCore import Qt, QDir, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QGroupBox, QComboBox, QLineEdit, QMessageBox, QFileDialog
)
from PySide6.QtGui import QFont
from PySide6.QtWebEngineWidgets import QWebEngineView
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.core.report_generator import ReportGenerator
from app.utils.signal_manager import SignalManager
from app.utils.icon_manager import IconManager
from app.ui.widgets.custom_widgets import PrimaryButton

class FirstChildhoodView(QWidget):
    """
    Widget que representa a tela da Primeira Infância.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        self.report_generator = ReportGenerator()
        self.icon_manager = IconManager()
        self.all_children_data = []
        self.web_view_for_pdf = QWebEngineView()
        
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        
        SignalManager().families_updated.connect(self.load_children_to_table)
        SignalManager().theme_updated.connect(self.apply_styles)
        
        self.load_children_to_table()
        logging.info("FirstChildhoodView inicializada.")

    def setup_ui(self):
        """ Configura a interface da view. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        self.title_label = QLabel("Crianças na Primeira Infância (0-6 anos)")
        self.title_label.setObjectName("viewTitle")
        main_layout.addWidget(self.title_label)
        
        main_layout.addWidget(self.create_filter_group())

        self.results_table = QTableWidget()
        self.results_table.setColumnCount(8)
        self.results_table.setHorizontalHeaderLabels([
            "Nome da Criança", "Idade", "CPF da Criança", 
            "Parentesco", "Responsável da Família", "ID Família",
            "Endereço", "Nº Membros Família"
        ])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        main_layout.addWidget(self.results_table)

    def create_filter_group(self):
        """ Cria o grupo de filtros e ações. """
        group = QGroupBox("Filtros e Ações")
        main_layout = QVBoxLayout(group)
        
        filters_layout = QHBoxLayout()
        filters_layout.addWidget(QLabel("Ordenar por:"))
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Padrão", "Idade (Crescente)"])
        filters_layout.addWidget(self.sort_combo)

        filters_layout.addWidget(QLabel("Endereço:"))
        self.address_filter_input = QLineEdit()
        self.address_filter_input.setPlaceholderText("Parte do endereço...")
        filters_layout.addWidget(self.address_filter_input)
        
        filters_layout.addWidget(QLabel("Nº Membros:"))
        self.members_filter_input = QLineEdit()
        self.members_filter_input.setPlaceholderText("Ex: 3, >2, <5")
        self.members_filter_input.setFixedWidth(120)
        filters_layout.addWidget(self.members_filter_input)
        
        main_layout.addLayout(filters_layout)
        
        actions_layout = QHBoxLayout()
        self.filter_button = PrimaryButton("Aplicar Filtros")
        self.refresh_button = QPushButton("Limpar e Atualizar")
        self.save_pdf_button = QPushButton("Salvar em PDF")
        
        self.filter_button.setIcon(self.icon_manager.get_icon("Buscar", "#FFFFFF"))
        self.refresh_button.setIcon(self.icon_manager.get_icon("Limpar", "#1F2937"))
        self.save_pdf_button.setIcon(self.icon_manager.get_icon("Salvar", "#1F2937"))

        self.filter_button.setIconSize(QSize(16, 16))
        self.refresh_button.setIconSize(QSize(16, 16))
        self.save_pdf_button.setIconSize(QSize(16, 16))

        actions_layout.addWidget(self.filter_button)
        actions_layout.addWidget(self.refresh_button)
        actions_layout.addStretch()
        actions_layout.addWidget(self.save_pdf_button)
        main_layout.addLayout(actions_layout)
        
        return group

    def apply_styles(self):
        """ Aplica os estilos dinâmicos que dependem do tema. """
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        self.title_label.setFont(title_font)

    def connect_signals(self):
        """ Conecta os sinais dos widgets. """
        self.refresh_button.clicked.connect(self.load_children_to_table)
        self.filter_button.clicked.connect(self.filter_and_display_data)
        self.save_pdf_button.clicked.connect(self.save_report_as_pdf)

    def load_children_to_table(self):
        """ Carrega os dados do banco e reseta os filtros. """
        logging.info("Recarregando dados da Primeira Infância...")
        self.address_filter_input.clear()
        self.members_filter_input.clear()
        self.sort_combo.setCurrentIndex(0)
        
        self.all_children_data = self.db_manager.get_first_childhood_members_details() or []
        
        self.filter_and_display_data()

    def filter_and_display_data(self):
        """ Aplica os filtros e a ordenação aos dados e exibe na tabela. """
        filtered_data = self.all_children_data[:]

        address_text = self.address_filter_input.text().lower()
        if address_text:
            filtered_data = [
                child for child in filtered_data 
                if address_text in (child.get('address') or '').lower()
            ]

        members_text = self.members_filter_input.text()
        if members_text:
            filtered_data = [
                child for child in filtered_data
                if self._check_member_count(child['member_count'], members_text)
            ]
        
        sort_option = self.sort_combo.currentText()
        if sort_option == "Idade (Crescente)":
            filtered_data.sort(key=lambda x: x['child_age'])
        
        self.populate_table(filtered_data)

    def _check_member_count(self, count, rule):
        """ Verifica se a contagem de membros atende a uma regra. """
        rule = rule.strip()
        try:
            if rule.startswith('>'):
                return count > int(rule[1:])
            elif rule.startswith('<'):
                return count < int(rule[1:])
            else:
                return count == int(rule)
        except (ValueError, IndexError):
            return True

    def populate_table(self, data):
        """ Preenche a tabela com os dados fornecidos. """
        self.results_table.setRowCount(0)
        for row, child in enumerate(data):
            self.results_table.insertRow(row)
            self.results_table.setItem(row, 0, QTableWidgetItem(child['child_name']))
            self.results_table.setItem(row, 1, QTableWidgetItem(str(child['child_age'])))
            self.results_table.setItem(row, 2, QTableWidgetItem(child['child_cpf']))
            self.results_table.setItem(row, 3, QTableWidgetItem(child['kinship']))
            self.results_table.setItem(row, 4, QTableWidgetItem(child['responsible_name']))
            self.results_table.setItem(row, 5, QTableWidgetItem(str(child['family_id'])))
            self.results_table.setItem(row, 6, QTableWidgetItem(child.get('address', 'N/A')))
            self.results_table.setItem(row, 7, QTableWidgetItem(str(child.get('member_count', 'N/A'))))

    def save_report_as_pdf(self):
        """
        Gera e salva um relatório em PDF com base na seleção do usuário.
        """
        selected_items = self.results_table.selectedItems()
        data_to_report = []
        report_title = ""

        if selected_items:
            reply = QMessageBox.question(
                self, "Tipo de Relatório",
                "Você selecionou uma criança. Deseja gerar um relatório apenas para a família desta criança ou para toda a lista visível?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                selected_row = self.results_table.row(selected_items[0])
                family_id_str = self.results_table.item(selected_row, 5).text()
                family_name = self.results_table.item(selected_row, 4).text()
                
                # --- CORREÇÃO INICIA AQUI ---
                # A causa do erro é a comparação de tipos diferentes (int do banco com str da tabela).
                # Convertendo o ID da família para inteiro para a filtragem funcionar corretamente.
                try:
                    family_id_int = int(family_id_str)
                    data_to_report = [
                        child for child in self.all_children_data 
                        if child.get('family_id') == family_id_int
                    ]
                except (ValueError, TypeError):
                    # Se houver um erro na conversão, a lista fica vazia, o que é seguro.
                    data_to_report = []
                # --- CORREÇÃO TERMINA AQUI ---

                report_title = f"Relatório da Família de {family_name}"
            elif reply == QMessageBox.StandardButton.No:
                data_to_report = self._get_visible_table_data()
                report_title = "Relatório - Crianças na Primeira Infância (Lista Filtrada)"
            else:
                return
        else:
            data_to_report = self._get_visible_table_data()
            report_title = "Relatório - Crianças na Primeira Infância (Lista Completa)"

        if not data_to_report:
            QMessageBox.information(self, "Nenhum Dado", "Não há dados para gerar o relatório.")
            return

        # --- MELHORIA ---
        # Passando o título dinâmico para o gerador de relatórios.
        html_content = self.report_generator.generate_first_childhood_report(data_to_report, report_title)
        
        dialog = QFileDialog(self, "Salvar Relatório como PDF", QDir.homePath(), "PDF files (*.pdf)")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix("pdf")
        
        if dialog.exec():
            filepath = dialog.selectedFiles()[0]
            self.web_view_for_pdf.setHtml(html_content)
            
            def print_page(success):
                if success:
                    self.web_view_for_pdf.page().printToPdf(filepath)
                    QMessageBox.information(self, "Sucesso", f"Relatório salvo com sucesso em:\n{filepath}")
                else:
                    QMessageBox.critical(self, "Erro", "Não foi possível carregar o conteúdo para gerar o PDF.")
                try:
                    self.web_view_for_pdf.loadFinished.disconnect(print_page)
                except RuntimeError:
                    pass
            
            self.web_view_for_pdf.loadFinished.connect(print_page)

    def _get_visible_table_data(self):
        """ Coleta todos os dados das linhas atualmente visíveis na tabela. """
        visible_data = []
        for row in range(self.results_table.rowCount()):
            if not self.results_table.isRowHidden(row):
                child_data = {
                    'child_name': self.results_table.item(row, 0).text(),
                    'child_age': self.results_table.item(row, 1).text(),
                    'child_cpf': self.results_table.item(row, 2).text(),
                    'kinship': self.results_table.item(row, 3).text(),
                    'responsible_name': self.results_table.item(row, 4).text(),
                    'address': self.results_table.item(row, 6).text(),
                    'member_count': self.results_table.item(row, 7).text(),
                    # Adicionando o ID da família para consistência, embora não seja usado no relatório atual
                    'family_id': self.results_table.item(row, 5).text()
                }
                visible_data.append(child_data)
        return visible_data
