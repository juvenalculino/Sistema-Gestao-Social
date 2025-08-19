# -*- coding: utf-8 -*-

"""
Módulo de Funções Auxiliares (Helpers)

Este módulo contém funções utilitárias genéricas que podem ser usadas
em várias partes da aplicação, como cálculos de data, formatação, etc.
"""

from datetime import date, datetime
import unicodedata
import socket
import logging


# --- NOVA FUNÇÃO ADICIONADA AQUI ---
def check_internet_connection(host="8.8.8.8", port=53, timeout=3):
    """
    Verifica a conexão com a internet tentando se conectar a um host conhecido.

    Esta função tenta estabelecer uma conexão TCP com um servidor confiável
    (por padrão, o DNS do Google) para determinar se há uma conexão
    ativa com a internet.

    Args:
        host (str): O endereço IP do host a ser verificado.
        port (int): A porta a ser verificada. A porta 53 é usada para DNS.
        timeout (int): O tempo em segundos para aguardar por uma resposta.

    Returns:
        bool: True se a conexão for bem-sucedida, False caso contrário.
    """
    try:
        socket.setdefaulttimeout(timeout)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((host, port))
        return True
    except (socket.error, socket.timeout) as ex:
        logging.warning(f"Falha na verificação de conexão com a internet: {ex}")
        return False


def calculate_age(birth_date: date) -> int:
    """
    Calcula a idade de uma pessoa com base na sua data de nascimento.

    :param birth_date: Um objeto date ou datetime representando a data de nascimento.
    :return: A idade da pessoa em anos completos.
    """
    if not isinstance(birth_date, date):
        # Tenta converter se for uma string no formato 'YYYY-MM-DD'
        try:
            # Garante que o objeto seja convertido para string antes do parsing
            birth_date = datetime.strptime(str(birth_date), '%Y-%m-%d').date()
        except (ValueError, TypeError):
            return 0

    today = date.today()
    # Lógica para calcular a idade completa
    age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    return age

def remove_accents(input_str: str) -> str:
    """
    Remove acentos de uma string, normalizando-a.
    Exemplo: 'José' -> 'Jose'
    
    :param input_str: A string de entrada com possíveis acentos.
    :return: A string sem acentos.
    """
    if not isinstance(input_str, str):
        return input_str
    
    # Normaliza a string para a forma NFKD (Normalization Form Compatibility Decomposition)
    nfkd_form = unicodedata.normalize('NFKD', input_str)
    # Retorna uma nova string contendo apenas os caracteres que não são de combinação (acentos)
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

if __name__ == '__main__':
    # Bloco para testes rápidos do módulo
    print("--- Testando a função calculate_age ---")
    
    dob1 = date(1990, 5, 15)
    print(f"Nascido em {dob1.strftime('%d/%m/%Y')} tem {calculate_age(dob1)} anos.")

    dob2 = date(2022, 1, 10)
    print(f"Nascido em {dob2.strftime('%d/%m/%Y')} tem {calculate_age(dob2)} anos.")

    # Teste com data de hoje para verificar se o cálculo está correto
    today = date.today()
    dob3 = date(today.year - 25, today.month, today.day)
    print(f"Nascido em {dob3.strftime('%d/%m/%Y')} tem {calculate_age(dob3)} anos.")
    
    # Teste com data de nascimento no futuro (deve retornar -1 ou 0 dependendo da lógica)
    future_dob = date(today.year + 1, today.month, today.day)
    print(f"Nascido em {future_dob.strftime('%d/%m/%Y')} tem {calculate_age(future_dob)} anos.")
