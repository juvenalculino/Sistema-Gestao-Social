# -*- coding: utf-8 -*-

"""
Módulo de Validação de Dados

Este módulo contém funções para validar formatos de dados específicos,
como CPF e NIS, garantindo a integridade dos dados antes de serem
inseridos no banco de dados.
"""

import re
import logging
from datetime import date, timedelta
from app.utils.helpers import calculate_age



    
    
def clean_number(number_str):
    """
    Remove todos os caracteres não numéricos de uma string.
    :param number_str: String contendo um número (ex: '123.456.789-01').
    :return: String contendo apenas os dígitos.
    """
    if not isinstance(number_str, str):
        return ""
    return re.sub(r'\D', '', number_str)

def validate_cpf(cpf: str) -> bool:
    """
    Valida um número de CPF brasileiro.

    A validação segue o algoritmo padrão de cálculo dos dígitos verificadores.
    CPFs com todos os dígitos iguais são considerados inválidos.

    :param cpf: O CPF a ser validado (pode conter pontuação).
    :return: True se o CPF for válido, False caso contrário.
    """
    cpf = clean_number(cpf)

    if len(cpf) != 11:
        logging.warning(f"Tentativa de validação de CPF com tamanho inválido: {cpf}")
        return False

    if cpf == cpf[0] * 11:
        return False

    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    resto = (soma * 10) % 11
    if resto == 10: resto = 0
    if resto != int(cpf[9]): return False

    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    resto = (soma * 10) % 11
    if resto == 10: resto = 0
    if resto != int(cpf[10]): return False

    logging.info(f"CPF {cpf} validado com sucesso.")
    return True

def validate_nis_format(nis: str) -> bool:
    """
    Valida estritamente se o NIS tem 11 dígitos numéricos.
    Retorna True se o campo estiver vazio, pois não é obrigatório.
    """
    if not nis: # NIS não é obrigatório
        return True
    nis_cleaned = clean_number(nis)
    return len(nis_cleaned) == 11 and nis_cleaned.isdigit()

def validate_age(dob: date, min_age: int = None, max_age: int = None) -> tuple[bool, int]:
    """
    Valida se a idade calculada a partir da data de nascimento está em um intervalo.
    Retorna uma tupla (é_valido, idade_calculada).
    """
    if not isinstance(dob, date):
        return False, 0
        
    age = calculate_age(dob)
    if min_age is not None and age < min_age:
        return False, age
    if max_age is not None and age > max_age:
        return False, age
    return True, age

def validate_child_age(child_dob: date, parent_dob: date, min_diff_years: int = 12) -> bool:
    """
    Valida se a criança é mais nova que o pai/mãe por uma diferença mínima de anos.
    """
    if not all(isinstance(d, date) for d in [child_dob, parent_dob]):
        return False
    
    # Verifica se a data de nascimento do filho é posterior à do pai/mãe
    if child_dob <= parent_dob:
        return False
        
    # Verifica a diferença mínima de anos
    if (child_dob - parent_dob) < timedelta(days=365 * min_diff_years):
        return False
        
    return True
