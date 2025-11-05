from flask import Flask, render_template, request, jsonify
import json
import random
import os
import difflib
import threading
import unicodedata

app = Flask(__name__)

# Caminho absoluto do JSON
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(BASE_DIR, "respostas.json")

# Trava para escrita no arquivo
write_lock = threading.Lock()

# Função para normalizar texto (remove acentos, deixa minúsculo)
def normalizar(texto):
    return unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('utf-8').lower().strip()

# Carrega base de respostas do JSON (se não existir, cria vazio)
def load_respostas():
    if not os.path.exists(JSON_PATH):
        with open(JSON_PATH, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=4)
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

base_respostas = load_respostas()

import unicodedata

def normalizar(texto):
    texto = texto.lower()
    texto = ''.join(
        c for c in unicodedata.normalize('NFD', texto)
        if unicodedata.category(c) != 'Mn'
    )
    texto = texto.replace('c', 'k')  # exemplo específico
    return texto

import Levenshtein

def achar_chave_similar_levenshtein(pergunta_usuario):
    pergunta_usuario = normalizar(pergunta_usuario)
    melhor_chave = None
    menor_dist = float('inf')

    for chave in base_respostas.keys():
        chave_norm = normalizar(chave)
        dist = Levenshtein.distance(pergunta_usuario, chave_norm)
        if dist < menor_dist:
            menor_dist = dist
            melhor_chave = chave
    
    # define cutoff, por exemplo, aceita até 3 erros
    if menor_dist <= 3:
        return melhor_chave
    return None

# Função que encontra a chave mais parecida
def achar_chave_similar(prompt, cutoff=0.6):
    prompt_norm = normalizar(prompt)
    chaves = list(base_respostas.keys())
    if not chaves:
        return None, 0.0
    chaves_norm = [normalizar(c) for c in chaves]
    matches = difflib.get_close_matches(prompt_norm, chaves_norm, n=1, cutoff=cutoff)
    if matches:
        idx = chaves_norm.index(matches[0])
        return chaves[idx], difflib.SequenceMatcher(None, prompt_norm, matches[0]).ratio()
    return None, 0.0

# Função principal que gera resposta
def gerar_resposta(prompt):
    prompt_norm = normalizar(prompt)
    
    # 1) Correspondência exata
    for chave in base_respostas:
        if normalizar(chave) in prompt_norm:
            return random.choice(base_respostas[chave])
    
    # 2) Correspondência similar
    chave_sim, score = achar_chave_similar(prompt)
    if chave_sim:
        return random.choice(base_respostas[chave_sim])
    
    # 3) Resposta padrão
    return "Não sei responder isso ainda, mas posso aprender."

# Página inicial
@app.route('/')
def home():
    return render_template('index.html')

# API para gerar resposta
@app.route('/api/generate', methods=['POST'])
def api_generate():
    data = request.get_json()
    prompt = data.get('prompt', '').strip()
    if not prompt:
        return jsonify({'ok': False, 'error': 'Prompt vazio.'}), 400

    resposta = gerar_resposta(prompt)
    return jsonify({'ok': True, 'response': resposta})

# API para ensinar nova pergunta/resposta
@app.route('/api/teach', methods=['POST'])
def api_teach():
    data = request.get_json()
    pergunta = data.get('pergunta', '').strip()
    resposta_text = data.get('resposta', '').strip()
    if not pergunta or not resposta_text:
        return jsonify({'ok': False, 'error': 'Pergunta ou resposta vazia.'}), 400

    global base_respostas
    base_respostas = load_respostas()

    # Verifica se já existe pergunta parecida
    chave_existente, score = achar_chave_similar(pergunta, cutoff=0.8)
    if chave_existente and score >= 0.8:
        with write_lock:
            base_respostas[chave_existente].append(resposta_text)
            with open(JSON_PATH, "w", encoding="utf-8") as f:
                json.dump(base_respostas, f, ensure_ascii=False, indent=4)
        return jsonify({'ok': True, 'message': f'Adicionado resposta à chave existente: {chave_existente}'})
    else:
        chave_nova = pergunta.lower()
        with write_lock:
            base_respostas[chave_nova] = [resposta_text]
            with open(JSON_PATH, "w", encoding="utf-8") as f:
                json.dump(base_respostas, f, ensure_ascii=False, indent=4)
        return jsonify({'ok': True, 'message': f'Nova chave criada: {chave_nova}'})

if __name__ == '__main__':
    base_respostas = load_respostas()
    app.run(debug=True)




