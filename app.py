# app.py

# 1. IMPORTAÇÕES
from flask import Flask, request, jsonify
import sqlite3
from flask_cors import CORS
from datetime import datetime
import json

# 2. INICIALIZAÇÃO DO FLASK E CORS (Cria a variável 'app')
app = Flask(__name__)
# Configuração do CORS para resolver o erro OPTIONS 404
CORS(app, resources={r"/*": {"origins": "*"}}) 
DATABASE = "database_teste.db" 

# 3. DADOS E CONFIGURAÇÕES
PRECOS = {
    'pq_15_2kg': 20.00, 'pq_25_2kg': 30.00, 'pq_50_2kg': 40.00, 'pq_90_2kg': 60.00,
    'pq_15_1kg': 10.00, 'pq_25_1kg': 15.00, 'pq_50_1kg': 20.00, 'pq_70_1kg': 30.00,
    'palito': 70.00, 'chipa': 55.00, 'par_25': 42.00, 'par_70': 90.00,
}

NOMES_PRODUTOS = {
    'pq_15_2kg': 'Pão de Queijo 15gr (2kg)', 'pq_25_2kg': 'Pão de Queijo 25gr (2kg)', 
    'pq_50_2kg': 'Pão de Queijo 50gr (2kg)', 'pq_90_2kg': 'Pão de Queijo 90gr (2kg)',
    'pq_15_1kg': 'Pão de Queijo 15gr (1kg)', 'pq_25_1kg': 'Pão de Queijo 25gr (1kg)', 
    'pq_50_1kg': 'Pão de Queijo 50gr (1kg)', 'pq_70_1kg': 'Pão de Queijo 70gr (1kg)',
    'palito': 'Palito Provolone', 'chipa': 'Chipa', 'par_25': 'Parmesão (25gr)', 
    'par_70': 'Parmesão (70gr)',
}


# 4. FUNÇÕES DE BANCO DE DADOS

def connect_db():
    """Cria a conexão com o SQLite."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row 
    return conn

def criar_tabela():
    """Cria a tabela de pedidos se ela não existir."""
    conn = connect_db()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        contato TEXT NOT NULL,
        data TEXT,
        status TEXT,
        valor_total REAL,
        itens_json TEXT
    )
    """)
    conn.commit()
    conn.close()

def limpar_dados():
    """Limpa todos os dados (USO APENAS PARA TESTES)."""
    conn = connect_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM pedidos") 
    cur.execute("DELETE FROM sqlite_sequence WHERE name='pedidos'") 
    conn.commit()
    conn.close()

def inserir_dados_teste():
    """Insere pedidos de teste se o banco de dados estiver vazio."""
    conn = connect_db()
    cur = conn.cursor()
    
    if cur.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0] > 0:
        conn.close()
        return 
        
    print("--- Inserindo Pedidos de Teste ---")
    
    agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    # Pedido 1 (Novo)
    cur.execute("""
        INSERT INTO pedidos (nome, contato, data, status, valor_total, itens_json)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        "Restaurante Sabor & Arte", "João (11 9999-0000)", agora, "Novo", 
        100.00, json.dumps({"pq_15_2kg": "2", "pq_50_2kg": "1"}) 
    ))

    # Pedido 2 (Em Preparo)
    cur.execute("""
        INSERT INTO pedidos (nome, contato, data, status, valor_total, itens_json)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        "Dona Maria - Residência", "Rua das Flores, 123", agora, "Em Preparo", 
        125.00, json.dumps({"palito": "1", "chipa": "1", "pq_70_1kg": "2"}) 
    ))
    
    conn.commit()
    conn.close()
    print("--- Dados de Teste Inseridos com Sucesso ---")


# 5. ROTAS DE API (ENDPOINTS)

@app.route("/pedido", methods=["POST", "OPTIONS"])
def salvar_pedido():
    """Recebe um novo pedido do frontend e salva no banco de dados."""
    try:
        if request.method == 'OPTIONS':
            # O CORS deve lidar com isso, mas esta é uma segurança extra
            return jsonify({}), 200

        data = request.json
        nome = data.get("nome")
        contato = data.get("contato")
        itens = data.get("itens", {})

        if not nome or not contato or not itens:
            return jsonify({"status": "erro", "msg": "Dados incompletos."}), 400

        # Calcula o Valor Total
        valor_total = 0.0
        for item_id, quantidade_str in itens.items():
            if item_id in PRECOS:
                quantidade = int(quantidade_str) if quantidade_str.isdigit() else 0
                valor_total += PRECOS[item_id] * quantidade
        
        if valor_total <= 0:
            return jsonify({"status": "erro", "msg": "Nenhum item válido selecionado."}), 400

        # Salva no Banco de Dados
        conn = connect_db()
        cur = conn.cursor()
        
        agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        
        cur.execute("""
            INSERT INTO pedidos (nome, contato, data, status, valor_total, itens_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            nome, 
            contato, 
            agora, 
            "Novo", 
            valor_total, 
            json.dumps(itens)
        ))
        
        conn.commit()
        conn.close()

        return jsonify({"status": "ok", "msg": "Pedido criado com sucesso!", "id": cur.lastrowid}), 201

    except Exception as e:
        print(f"Erro ao salvar pedido: {e}")
        return jsonify({"status": "erro", "msg": "Erro interno do servidor."}), 500


@app.route("/pedidos-dia", methods=["GET"])
def listar_pedidos_dia():
    """Retorna a lista de pedidos de hoje para a tabela do dashboard."""
    hoje = datetime.now().strftime("%d/%m/%Y") 
    
    conn = connect_db()
    cur = conn.cursor()

    registros = cur.execute("""
        SELECT id, nome, contato, data, status, valor_total, itens_json
        FROM pedidos
        WHERE data LIKE ? || '%'
        ORDER BY id DESC
    """, (hoje,)).fetchall()

    conn.close()

    pedidos = []
    for p in registros:
        
        try:
            itens_dict = json.loads(p["itens_json"])
        except json.JSONDecodeError:
            continue
        
        # Cria um resumo conciso
        itens_resumo = []
        for produto_id, quantidade_str in itens_dict.items():
            quantidade = int(quantidade_str) if quantidade_str else 0
            if quantidade > 0:
                nome_produto = NOMES_PRODUTOS.get(produto_id, produto_id)
                itens_resumo.append(f"{quantidade}x {nome_produto}")
        
        itens_detalhe = ', '.join(itens_resumo[:2])
        if len(itens_resumo) > 2:
            itens_detalhe += f' (+{len(itens_resumo) - 2} itens)'

        pedidos.append({
            "id_pedido": p["id"],
            "cliente": p["nome"],
            "contato": p["contato"],
            "data_hora": p["data"],
            "status": p["status"],
            "valor_total": float(f'{p["valor_total"]:.2f}'),
            "itens_detalhe": itens_detalhe
        })

    return jsonify(pedidos)


@app.route("/pedido-detalhe/<int:pedido_id>", methods=["GET"])
def pedido_detalhe(pedido_id):
    """Retorna os detalhes completos dos itens de um pedido (para o modal)."""
    conn = connect_db()
    cur = conn.cursor()
    
    registro = cur.execute(
        "SELECT itens_json FROM pedidos WHERE id = ?", (pedido_id,)
    ).fetchone()
    
    conn.close()
    
    if not registro:
        return jsonify({"status": "erro", "msg": "Pedido não encontrado"}), 404
        
    try:
        itens_dict = json.loads(registro["itens_json"])
        
        itens_lista = []
        for produto_id, quantidade_str in itens_dict.items():
            quantidade = int(quantidade_str) if quantidade_str else 0
            if quantidade > 0:
                itens_lista.append({
                    "nome": NOMES_PRODUTOS.get(produto_id, produto_id),
                    "quantidade": quantidade
                })
        
        return jsonify(itens_lista)
        
    except Exception as e:
        return jsonify({"status": "erro", "msg": "Erro interno ao processar itens"}), 500


@app.route("/atualizar-status", methods=["POST"])
def atualizar_status():
    """Atualiza o campo 'status' de um pedido."""
    try:
        data = request.json
        pedido_id = str(data.get("id")) 
        novo_status = data.get("status")

        if not pedido_id or not novo_status:
            return jsonify({"status": "erro", "msg": "ID e Status são obrigatórios!"}), 400
        
        conn = connect_db()
        cur = conn.cursor()
        
        cur.execute(
            "UPDATE pedidos SET status = ? WHERE id = ?",
            (novo_status, pedido_id)
        )
        conn.commit()
        
        if cur.rowcount == 0:
            conn.close()
            return jsonify({"status": "erro", "msg": "Pedido não encontrado."}), 404

        conn.close()
        return jsonify({"status": "ok", "msg": f"Status do pedido {pedido_id} atualizado para {novo_status}"})

    except Exception as e:
        return jsonify({"status": "erro", "msg": "Erro interno ao atualizar status."}), 500


# 6. INICIALIZAÇÃO DO SERVIDOR

if __name__ == "__main__":
    criar_tabela()
    limpar_dados() # Limpa dados antigos antes de inserir novos testes
    inserir_dados_teste()
    
    app.run(host="0.0.0.0", port=5000, debug=True)