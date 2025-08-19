# -*- coding: utf-8 -*-

"""
Módulo Gerador de Relatórios - Aprimorado

Este módulo foi refatorado para incluir:
- Uma classe base para templates HTML, facilitando a manutenção.
- Funcionalidade para exportar dados para formato Excel (.xlsx) (usando Pandas).

Dependências necessárias: pip install pandas openpyxl
"""

import pandas as pd
import logging
from datetime import datetime, date
from app.utils.helpers import calculate_age

class BaseHtmlReport:
    """
    Classe base que serve como template para todos os relatórios HTML.
    Centraliza o cabeçalho, rodapé e estilos, evitando duplicação de código.
    """
    def _safe_date_format(self, date_value, date_format='%d/%m/%Y'):
        """Formata datas de forma segura, lidando com strings ou objetos datetime."""
        if isinstance(date_value, str):
            try:
                date_obj = datetime.fromisoformat(date_value.split(' ')[0])
                return date_obj.strftime(date_format)
            except (ValueError, TypeError):
                return date_value
        elif isinstance(date_value, (datetime, date)):
            return date_value.strftime(date_format)
        return str(date_value)

    def _generate_html_header(self, title):
        """Gera o cabeçalho e o estilo base para os relatórios HTML."""
        return f"""
        <!DOCTYPE html>
        <html lang="pt-BR">
        <head>
            <meta charset="UTF-8">
            <title>{title}</title>
            <style>
                body {{ font-family: 'Inter', Arial, sans-serif; margin: 25px; color: #333; }}
                h1 {{ color: #005A9C; border-bottom: 2px solid #005A9C; padding-bottom: 10px; }}
                h2 {{ color: #007BFF; border-bottom: 1px solid #eee; padding-bottom: 5px; margin-top: 30px; }}
                table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                .footer {{ margin-top: 30px; font-size: 0.8em; color: #777; text-align: center; }}
                .info-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }}
                .info-item {{ background-color: #f9f9f9; border: 1px solid #eee; padding: 15px; border-radius: 5px; }}
                .info-item strong {{ color: #005A9C; }}
            </style>
        </head>
        <body>
            <h1>{title}</h1>
        """

    def _generate_html_footer(self):
        """Gera o rodapé do relatório HTML."""
        now = datetime.now().strftime("%d/%m/%Y às %H:%M:%S")
        return f"""
            <div class="footer">
                <p>Relatório gerado pelo Sistema de Gestão Social (SGS) em {now}</p>
            </div>
        </body>
        </html>
        """

class ReportGenerator(BaseHtmlReport):
    """
    Classe que centraliza a lógica de geração e exportação de relatórios.
    """

    # --- MÉTODOS DE GERAÇÃO DE RELATÓRIOS HTML ---

    def generate_general_families_report(self, families):
        """Gera um relatório HTML com a lista geral de todas as famílias."""
        title = "Relatório Geral de Famílias"
        html = self._generate_html_header(title)
        
        html += "<table>"
        html += "<tr><th>ID</th><th>Responsável</th><th>CPF</th><th>Nº Membros</th><th>Endereço</th></tr>"
        for family in families:
            address = family.get('address') or 'N/A'
            html += f"""
            <tr>
                <td>{family['id']}</td>
                <td>{family['responsible_name']}</td>
                <td>{family['responsible_cpf']}</td>
                <td>{family.get('member_count', 'N/A')}</td>
                <td>{address}</td>
            </tr>
            """
        html += "</table>"
        html += self._generate_html_footer()
        return html

    def generate_single_family_report(self, details):
        """Gera um relatório HTML detalhado para uma única família."""
        family = details['family']
        title = f"Relatório Detalhado da Família de {family['responsible_name']}"
        html = self._generate_html_header(title)

        html += "<h2>Dados do Responsável</h2>"
        html += "<div class='info-grid'>"
        html += f"<div class='info-item'><strong>Nome:</strong> {family['responsible_name']}</div>"
        html += f"<div class='info-item'><strong>CPF:</strong> {family['responsible_cpf']}</div>"
        dob_formatted = self._safe_date_format(family['responsible_dob'])
        age = calculate_age(family['responsible_dob'])
        html += f"<div class='info-item'><strong>Data de Nasc.:</strong> {dob_formatted} ({age} anos)</div>"
        html += f"<div class='info-item'><strong>NIS:</strong> {family.get('responsible_nis', 'N/A')}</div>"
        html += f"<div class='info-item'><strong>Telefone:</strong> {family.get('phone', 'N/A')}</div>"
        html += f"<div class='info-item'><strong>Endereço:</strong> {family.get('address', 'N/A')}</div>"
        html += "</div>"

        if details.get('members'):
            html += "<h2>Membros da Família</h2>"
            html += "<table><tr><th>Nome</th><th>CPF</th><th>Parentesco</th><th>Idade</th></tr>"
            for member in details['members']:
                age = calculate_age(member['dob'])
                html += f"<tr><td>{member['name']}</td><td>{member['cpf']}</td><td>{member['kinship']}</td><td>{age}</td></tr>"
            html += "</table>"

        if details.get('follow_ups'):
            html += "<h2>Histórico de Acompanhamentos</h2>"
            html += "<table><tr><th>Data</th><th>Profissional</th><th>Descrição</th></tr>"
            for fu in details['follow_ups']:
                date_formatted = self._safe_date_format(fu['follow_up_date'])
                html += f"<tr><td>{date_formatted}</td><td>{fu['professional_name']}</td><td>{fu['description']}</td></tr>"
            html += "</table>"
        
        html += self._generate_html_footer()
        return html

    # --- MÉTODO MODIFICADO ---
    def generate_first_childhood_report(self, children_data, report_title="Relatório - Crianças na Primeira Infância (0-6 anos)"):
        """Gera um relatório HTML com a lista de crianças na primeira infância."""
        # O título agora é recebido como um parâmetro, tornando o relatório mais dinâmico.
        html = self._generate_html_header(report_title)
        
        if not children_data:
            html += "<p>Nenhuma criança na faixa etária da primeira infância foi encontrada.</p>"
        else:
            html += "<table>"
            html += "<tr><th>Nome da Criança</th><th>CPF</th><th>Idade</th><th>Endereço</th><th>Nome do Responsável</th></tr>"
            for child in children_data:
                html += f"""
                <tr>
                    <td>{child['child_name']}</td>
                    <td>{child['child_cpf']}</td>
                    <td>{child['child_age']}</td>
                    <td>{child.get('address', 'N/A')}</td>
                    <td>{child['responsible_name']}</td>
                </tr>
                """
            html += "</table>"
        html += self._generate_html_footer()
        return html

    def generate_families_by_program_report(self, families, program_name):
        """Gera um relatório HTML de famílias inscritas em um programa social específico."""
        title = f"Relatório de Famílias no Programa: {program_name}"
        html = self._generate_html_header(title)
        
        if not families:
            html += f"<p>Nenhuma família encontrada para o programa '{program_name}'.</p>"
        else:
            html += "<table>"
            html += "<tr><th>ID da Família</th><th>Nome do Responsável</th><th>CPF</th><th>Endereço</th><th>Nº de Membros</th></tr>"
            for family in families:
                address = family.get('address', 'N/A')
                member_count = family.get('member_count', 'N/A')
                html += f"""
                <tr>
                    <td>{family['id']}</td>
                    <td>{family['responsible_name']}</td>
                    <td>{family['responsible_cpf']}</td>
                    <td>{address}</td>
                    <td>{member_count}</td>
                </tr>
                """
            html += "</table>"
        html += self._generate_html_footer()
        return html

    # --- NOVA FUNCIONALIDADE: Exportação para Excel ---
    # --- FUNÇÃO DE EXPORTAÇÃO PARA EXCEL (ALTERADA) ---
    def export_families_to_excel(self, families_details: list, file_path: str):
        """
        Exporta os dados detalhados de uma ou mais famílias para um arquivo Excel,
        incluindo os dados dos membros como colunas na aba principal de famílias.
        """
        try:
            all_families_data = []
            all_followups_data = []

            # Itera sobre cada família para processar e achatar os dados
            for details in families_details:
                family_info = details.get('family', {})
                family_id = family_info.get('id')
                
                # Adiciona os dados dos membros como novas colunas
                members = details.get('members', [])
                for i, member in enumerate(members):
                    # Cria colunas dinâmicas para cada membro (ex: membro_1_nome)
                    family_info[f'membro_{i+1}_nome'] = member.get('name', 'N/A')
                    family_info[f'membro_{i+1}_cpf'] = member.get('cpf', 'N/A')
                
                all_families_data.append(family_info)
                
                # Mantém os acompanhamentos em uma aba separada para clareza
                for followup in details.get('follow_ups', []):
                    followup['family_id'] = family_id # Garante a referência
                    all_followups_data.append(followup)

            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                # Cria a aba de Famílias com os dados dos membros já incluídos
                if all_families_data:
                    pd.DataFrame(all_families_data).to_excel(writer, sheet_name='Familias_e_Membros', index=False)
                
                # A aba de Acompanhamentos continua separada
                if all_followups_data:
                    pd.DataFrame(all_followups_data).to_excel(writer, sheet_name='Acompanhamentos', index=False)
            
            logging.info(f"Relatório Excel salvo com sucesso em: {file_path}")
            return True
        except Exception as e:
            logging.error(f"Erro ao exportar para Excel: {e}")
            return False
