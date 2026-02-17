import os
import io
import datetime
import json
from functools import wraps
from flask import Flask, render_template_string, request, redirect, url_for, flash, send_file, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func, text
from jinja2 import DictLoader

# ==========================================
# CONFIGURAÇÕES E SETUP
# ==========================================

app = Flask(__name__)
app.config['SECRET_KEY'] = 'new_fenix_ultra_secret_6199'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///new_fenix_erp.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

COMPANY_DATA = {
    'name': 'New Fênix Drinks',
    'responsible': 'Brenda Lorrany',
    'phone': '(61) 99311-7056',
    'email': 'Brenda.lorrany10000@gmail.com',
    'type': 'OPEN BAR'
}


# ==========================================
# MODELOS DO BANCO DE DADOS
# ==========================================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user')


class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(100))
    address = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.datetime.now)
    created_by = db.Column(db.String(50))
    is_deleted = db.Column(db.Boolean, default=False, server_default="0")


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    created_by = db.Column(db.String(50))


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=False)
    date = db.Column(db.DateTime, default=datetime.datetime.now)
    event_date = db.Column(db.Date)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='Contrato Fechado')
    created_by = db.Column(db.String(50))

    client = db.relationship('Client', backref='sales')
    service = db.relationship('Service')
    payments = db.relationship('Payment', backref='sale', cascade="all, delete-orphan")

    @property
    def total_paid(self):
        return sum(p.amount for p in self.payments)

    @property
    def balance_due(self):
        return round(self.total_amount - self.total_paid, 2)


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey('sale.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.datetime.now)
    method = db.Column(db.String(50))
    created_by = db.Column(db.String(50))


class Finance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(10), nullable=False)
    description = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), default='Geral')
    amount = db.Column(db.Float, nullable=False)
    due_date = db.Column(db.Date, default=datetime.date.today)
    created_by = db.Column(db.String(50))


# ==========================================
# TEMPLATES HTML
# ==========================================

BASE_HTML = """
<!DOCTYPE html>
<html lang="pt-pt">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ company.name }} | Gestão</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root { --dark-blue: #0A192F; --medium-blue: #112240; --accent-blue: #007BFF; --light-bg: #F8F9FA; }
        body { background-color: var(--light-bg); font-family: 'Inter', sans-serif; }
        .sidebar { width: 260px; height: 100vh; position: fixed; background: var(--dark-blue); color: white; z-index: 1000; }
        .nav-link { color: #A8B2D1; padding: 12px 25px; transition: 0.2s; border-left: 4px solid transparent; }
        .nav-link:hover, .nav-link.active { color: #fff; background: var(--medium-blue); border-left-color: var(--accent-blue); }
        .main-content { margin-left: 260px; padding: 30px; min-height: 100vh; }
        .top-navbar { margin-left: 260px; height: 70px; background: #fff; display: flex; align-items: center; justify-content: space-between; padding: 0 30px; border-bottom: 1px solid #dee2e6; }
        .stat-card { background: #fff; border-radius: 12px; padding: 20px; border: 1px solid #e3e6f0; height: 100%; transition: transform 0.2s; }
        .stat-card:hover { transform: translateY(-5px); }
        .btn-primary-blue { background: var(--dark-blue); color: #fff; border: none; padding: 10px 20px; border-radius: 8px; }
        .table-container { background: #fff; border-radius: 12px; overflow: hidden; border: 1px solid #e3e6f0; }
        @media (max-width: 992px) { .sidebar { display: none; } .main-content, .top-navbar { margin-left: 0; } }
        @media print { .sidebar, .top-navbar, .no-print { display: none !important; } .main-content { margin-left: 0; padding: 0; } }
    </style>
</head>
<body>
    <div class="sidebar">
        <div class="p-4 text-center">
            <h4 class="fw-bold">NEW FÊNIX</h4>
            <div class="mt-2">
                <i class="fas fa-circle text-success small"></i>
                <small class="text-info"> {{ current_user.username }}</small>
            </div>
        </div>
        <nav class="nav flex-column mt-3">
            <a class="nav-link" href="{{ url_for('dashboard') }}"><i class="fas fa-th-large me-2"></i> Dashboard</a>
            <a class="nav-link" href="{{ url_for('vendas') }}"><i class="fas fa-file-contract me-2"></i> Eventos e Orçamentos</a>
            <a class="nav-link" href="{{ url_for('financeiro') }}"><i class="fas fa-wallet me-2"></i> Financeiro</a>
            <a class="nav-link" href="{{ url_for('clientes') }}"><i class="fas fa-user-friends me-2"></i> Meus Clientes</a>
            <a class="nav-link" href="{{ url_for('servicos') }}"><i class="fas fa-concierge-bell me-2"></i> Serviços</a>
        </nav>
        <div class="position-absolute bottom-0 w-100 p-4">
            <a href="{{ url_for('logout') }}" class="text-white text-decoration-none small"><i class="fas fa-sign-out-alt me-2"></i> Sair</a>
        </div>
    </div>
    <div class="top-navbar">
        <span class="fw-bold text-muted">Gestão Open Bar</span>
        <div class="d-flex align-items-center">
            <span class="me-3 text-muted small"><i class="fas fa-user me-1"></i> {{ current_user.username|title }}</span>
            <span class="badge bg-primary">Ativo</span>
        </div>
    </div>
    <div class="main-content">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }} alert-dismissible fade show no-print" role="alert">
                        {{ message }}
                        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                    </div>
                {% endfor %}
            {% endif %}
        {% endwith %}
        {% block content %}{% endblock %}
    </div>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""

DASHBOARD_HTML = """
{% extends "base" %}
{% block content %}
<div class="d-flex justify-content-between align-items-center mb-4">
    <h4>Resumo do Negócio</h4>
    <div class="no-print">
        <button class="btn btn-outline-dark" data-bs-toggle="modal" data-bs-target="#modalRelatorio">
            <i class="fas fa-print me-2"></i> Imprimir Relatório Mensal
        </button>
    </div>
</div>

<div class="row g-4 mb-4">
    <div class="col-md-3"><div class="stat-card"><h6>Total Clientes</h6><h4>{{ count_clientes }}</h4><small class="text-muted">Cadastrados</small></div></div>
    <div class="col-md-3"><div class="stat-card"><h6>Contratos Fechados</h6><h4 class="text-success">{{ count_contratos }}</h4><small class="text-muted">Eventos confirmados</small></div></div>
    <div class="col-md-3"><div class="stat-card"><h6>Apenas Orçamento</h6><h4 class="text-warning">{{ count_orcamentos }}</h4><small class="text-muted">Em negociação</small></div></div>
    <div class="col-md-3"><div class="stat-card"><h6>Pendente Receber</h6><h4 class="text-danger">R$ {{ "%.2f"|format(total_pendente) }}</h4><small class="text-muted">Saldos de contratos</small></div></div>
</div>

<div class="row g-4 mb-4">
    <div class="col-md-4">
        <div class="stat-card bg-primary text-white">
            <h6>Faturamento Total</h6>
            <h4>R$ {{ "%.2f"|format(total_vendas) }}</h4>
        </div>
    </div>
    <div class="col-md-4">
        <div class="stat-card bg-success text-white">
            <h6>Total Recebido (Caixa)</h6>
            <h4>R$ {{ "%.2f"|format(total_recebido) }}</h4>
        </div>
    </div>
    <div class="col-md-4">
        <div class="stat-card bg-danger text-white">
            <h6>Total Saídas</h6>
            <h4>R$ {{ "%.2f"|format(total_despesas) }}</h4>
        </div>
    </div>
</div>

<div class="row g-4">
    <div class="col-lg-7">
        <div class="card p-4 shadow-sm" style="height: 350px;">
            <h6 class="fw-bold mb-3">Vendas dos Últimos 7 Dias</h6>
            <canvas id="salesChart"></canvas>
        </div>
    </div>
    <div class="col-lg-5">
        <div class="card p-4 shadow-sm overflow-auto" style="height: 350px;">
            <h6 class="fw-bold mb-3">Próximos Eventos</h6>
            {% for data_str, eventos in proximos_eventos.items() %}
                <div class="p-2 border-bottom">
                    <div class="d-flex justify-content-between align-items-center">
                        <strong>{{ data_str }}</strong>
                        <span class="badge rounded-pill bg-dark">{{ eventos|length }} evento(s)</span>
                    </div>
                    {% for e in eventos %}
                        <div class="small text-muted d-flex justify-content-between mt-1">
                            <span>- {{ e.client.name }}</span>
                            <span class="badge bg-secondary">{{ e.service.name }}</span>
                        </div>
                    {% endfor %}
                </div>
            {% else %}
                <p class="text-muted">Nenhum contrato fechado agendado.</p>
            {% endfor %}
        </div>
    </div>
</div>

<!-- Modal Relatório -->
<div class="modal fade" id="modalRelatorio" tabindex="-1">
    <div class="modal-dialog">
        <form action="{{ url_for('gerar_relatorio') }}" method="POST" target="_blank" class="modal-content">
            <div class="modal-header"><h5>Gerar Relatório de Período</h5></div>
            <div class="modal-body">
                <p class="small text-muted">Escolha as datas para gerar o resumo de entradas, saídas e novos clientes.</p>
                <div class="mb-3">
                    <label class="form-label">Data Início</label>
                    <input type="date" name="data_inicio" class="form-control" required>
                </div>
                <div class="mb-3">
                    <label class="form-label">Data Fim</label>
                    <input type="date" name="data_fim" class="form-control" required>
                </div>
            </div>
            <div class="modal-footer">
                <button type="submit" class="btn btn-primary w-100">Gerar Relatório Profissional</button>
            </div>
        </form>
    </div>
</div>

<script>
    new Chart(document.getElementById('salesChart'), {
        type: 'line',
        data: {
            labels: {{ chart_labels|safe }},
            datasets: [{ label: 'Vendas (R$)', data: {{ chart_data|safe }}, borderColor: '#007BFF', backgroundColor: 'rgba(0,123,255,0.1)', fill: true, tension: 0.3 }]
        },
        options: { maintainAspectRatio: false, plugins: { legend: { display: false } } }
    });
</script>
{% endblock %}
"""

RELATORIO_IMPRESSAO_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Relatório New Fênix</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body { background: white; padding: 40px; font-family: sans-serif; }
        .header { border-bottom: 2px solid #000; margin-bottom: 30px; padding-bottom: 10px; }
        table { font-size: 12px; }
        .section-title { background: #f0f0f0; padding: 5px 10px; font-weight: bold; margin-top: 20px; border-left: 5px solid #0A192F; }
        @media print { .btn-print { display: none; } }
    </style>
</head>
<body>
    <div class="text-end mb-4">
        <button onclick="window.print()" class="btn btn-dark btn-print">Imprimir Agora</button>
    </div>

    <div class="header d-flex justify-content-between align-items-center">
        <div>
            <h2 class="mb-0">NEW FÊNIX DRINKS</h2>
            <p class="mb-0 text-muted">Relatório de Gestão - Período: {{ inicio }} a {{ fim }}</p>
        </div>
        <div class="text-end">
            <p class="mb-0 small"><strong>Responsável:</strong> {{ company.responsible }}</p>
            <p class="mb-0 small"><strong>Gerado em:</strong> {{ hoje }}</p>
        </div>
    </div>

    <div class="row mb-4">
        <div class="col-4">
            <div class="card p-3 border-dark">
                <small>Total Entradas</small>
                <h4 class="text-success">R$ {{ "%.2f"|format(total_e) }}</h4>
            </div>
        </div>
        <div class="col-4">
            <div class="card p-3 border-dark">
                <small>Total Saídas</small>
                <h4 class="text-danger">R$ {{ "%.2f"|format(total_s) }}</h4>
            </div>
        </div>
        <div class="col-4">
            <div class="card p-3 border-dark">
                <small>Saldo do Período</small>
                <h4 class="{{ 'text-success' if (total_e - total_s) >= 0 else 'text-danger' }}">
                    R$ {{ "%.2f"|format(total_e - total_s) }}
                </h4>
            </div>
        </div>
    </div>

    <div class="section-title">DETALHAMENTO DE ENTRADAS (Pagamentos Recebidos)</div>
    <table class="table table-sm table-striped mt-2">
        <thead><tr><th>Data</th><th>Descrição / Cliente</th><th>Método</th><th>Valor</th></tr></thead>
        <tbody>
            {% for f in entradas %}
            <tr>
                <td>{{ f.due_date.strftime('%d/%m/%Y') }}</td>
                <td>{{ f.description }}</td>
                <td>{{ f.category }}</td>
                <td class="text-success">R$ {{ "%.2f"|format(f.amount) }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>

    <div class="section-title">DETALHAMENTO DE SAÍDAS (Gastos e Despesas)</div>
    <table class="table table-sm table-striped mt-2">
        <thead><tr><th>Data</th><th>Descrição</th><th>Categoria</th><th>Valor</th></tr></thead>
        <tbody>
            {% for f in saidas %}
            <tr>
                <td>{{ f.due_date.strftime('%d/%m/%Y') }}</td>
                <td>{{ f.description }}</td>
                <td>{{ f.category }}</td>
                <td class="text-danger">R$ {{ "%.2f"|format(f.amount) }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>

    <div class="section-title">NOVOS CLIENTES NO PERÍODO</div>
    <table class="table table-sm table-striped mt-2">
        <thead><tr><th>Data Cadastro</th><th>Nome</th><th>Telefone</th><th>Por</th></tr></thead>
        <tbody>
            {% for c in novos_clientes %}
            <tr>
                <td>{{ c.created_at.strftime('%d/%m/%Y') }}</td>
                <td>{{ c.name }}</td>
                <td>{{ c.phone }}</td>
                <td>{{ c.created_by }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>

    <div class="mt-5 text-center small text-muted">
        Documento gerado automaticamente pelo Sistema New Fênix ERP.
    </div>
</body>
</html>
"""

VENDAS_HTML = """
{% extends "base" %}
{% block content %}
<div class="d-flex justify-content-between mb-4">
    <h3>Gestão de Contratos</h3>
    <button class="btn btn-primary-blue" data-bs-toggle="modal" data-bs-target="#modalVenda">Novo Contrato/Orçamento</button>
</div>

<div class="card p-3 mb-4 shadow-sm border-0">
    <form class="row g-2">
        <div class="col-md-6"><input type="text" name="q" class="form-control" placeholder="Buscar cliente..." value="{{ query_search }}"></div>
        <div class="col-md-4"><input type="date" name="d" class="form-control" value="{{ date_search }}"></div>
        <div class="col-md-2"><button class="btn btn-dark w-100">Filtrar</button></div>
    </form>
</div>

<div class="table-container">
    <table class="table align-middle mb-0">
        <thead class="table-light">
            <tr>
                <th>Data Evento</th>
                <th>Cliente</th>
                <th>Status</th>
                <th>Valor Total</th>
                <th>Pago</th>
                <th class="text-danger">Falta Pagar</th>
                <th>Ações</th>
            </tr>
        </thead>
        <tbody>
            {% for v in vendas %}
            <tr {% if v.status == 'Orçamento' %}class="table-warning opacity-75"{% endif %}>
                <td>{{ v.event_date.strftime('%d/%m/%Y') if v.event_date }}</td>
                <td><strong>{{ v.client.name }}</strong><br><small class="text-muted">{{ v.service.name }}</small></td>
                <td><span class="badge {{ 'bg-success' if v.status == 'Contrato Fechado' else 'bg-warning text-dark' }}">{{ v.status }}</span></td>
                <td>R$ {{ "%.2f"|format(v.total_amount) }}</td>
                <td class="text-success">R$ {{ "%.2f"|format(v.total_paid) }}</td>
                <td class="fw-bold text-danger">R$ {{ "%.2f"|format(v.balance_due) }}</td>
                <td>
                    <button class="btn btn-sm btn-outline-primary" onclick="abrirParcelas({{ v.id }}, '{{ v.client.name }}', {{ v.total_amount }}, {{ v.total_paid }})">
                        <i class="fas fa-hand-holding-usd"></i> Receber
                    </button>
                    <a href="{{ url_for('excluir_venda', id=v.id) }}" class="text-danger ms-2" onclick="return confirm('Excluir este contrato?')"><i class="fas fa-trash"></i></a>
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>

<!-- Modal Novo Contrato -->
<div class="modal fade" id="modalVenda" tabindex="-1">
    <div class="modal-dialog">
        <form action="{{ url_for('add_venda') }}" method="POST" class="modal-content">
            <div class="modal-header"><h5>Novo Fechamento</h5></div>
            <div class="modal-body">
                <label class="form-label small">Cliente</label>
                <input list="clientes_list" name="client_name" class="form-control mb-3" placeholder="Digite para buscar o cliente..." required autocomplete="off">
                <datalist id="clientes_list">
                    {% for c in clientes %}<option value="{{ c.name }}">{% endfor %}
                </datalist>

                <label class="form-label small">Tipo de Serviço</label>
                <select name="service_id" class="form-select mb-3" required>
                    {% for s in servicos %}<option value="{{ s.id }}">{{ s.name }} (Base: R$ {{ s.price }})</option>{% endfor %}
                </select>

                <div class="row">
                    <div class="col-md-6">
                        <label class="form-label small">Data do Evento</label>
                        <input type="date" name="event_date" class="form-control mb-3" required>
                    </div>
                    <div class="col-md-6">
                        <label class="form-label small">Tipo de Registro</label>
                        <select name="status" class="form-select mb-3">
                            <option value="Contrato Fechado">Contrato Fechado</option>
                            <option value="Orçamento">Apenas Orçamento</option>
                        </select>
                    </div>
                </div>

                <div class="row">
                    <div class="col-md-6">
                        <label class="form-label small">Valor Total Negociado</label>
                        <input type="number" step="0.01" name="total_amount" class="form-control mb-3" placeholder="R$ 0,00" required>
                    </div>
                    <div class="col-md-6">
                        <label class="form-label small text-success fw-bold">Valor da Entrada</label>
                        <input type="number" step="0.01" name="entrada" class="form-control mb-3" placeholder="R$ 0,00" value="0.00">
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancelar</button>
                <button type="submit" class="btn btn-primary">Salvar Registro</button>
            </div>
        </form>
    </div>
</div>

<!-- Modal Pagamento Parcelas -->
<div class="modal fade" id="modalParcelas" tabindex="-1">
    <div class="modal-dialog">
        <form action="{{ url_for('add_pagamento') }}" method="POST" class="modal-content">
            <div class="modal-header"><h5 id="p_cliente">Receber Pagamento</h5></div>
            <div class="modal-body">
                <input type="hidden" name="sale_id" id="p_sale_id">
                <div class="card bg-light p-3 mb-3 border-0">
                    <div class="d-flex justify-content-between"><span>Total Contrato:</span><strong id="p_total"></strong></div>
                    <div class="d-flex justify-content-between text-success"><span>Já Recebido:</span><strong id="p_pago"></strong></div>
                    <hr>
                    <div class="d-flex justify-content-between text-danger"><span>Falta Receber:</span><strong id="p_falta"></strong></div>
                </div>
                <label class="form-label">Valor a Receber Agora</label>
                <input type="number" step="0.01" name="amount" class="form-control mb-3" required>
                <label class="form-label">Forma de Pagamento</label>
                <select name="method" class="form-select mb-3">
                    <option>Pix</option><option>Dinheiro</option><option>Cartão Crédito</option><option>Cartão Débito</option>
                </select>
            </div>
            <div class="modal-footer"><button type="submit" class="btn btn-success">Registrar Recebimento</button></div>
        </form>
    </div>
</div>

<script>
    function abrirParcelas(id, nome, total, pago) {
        document.getElementById('p_sale_id').value = id;
        document.getElementById('p_cliente').innerText = "Receber de: " + nome;
        document.getElementById('p_total').innerText = "R$ " + total.toFixed(2);
        document.getElementById('p_pago').innerText = "R$ " + pago.toFixed(2);
        document.getElementById('p_falta').innerText = "R$ " + (total - pago).toFixed(2);
        new bootstrap.Modal(document.getElementById('modalParcelas')).show();
    }
</script>
{% endblock %}
"""

# Restante dos templates (Financeiro, Clientes, Servicos, Login) mantidos do original...
# Re-incluindo apenas para garantir completude
FINANCEIRO_HTML = """
{% extends "base" %}
{% block content %}
<div class="d-flex justify-content-between mb-4">
    <h3>Controle Financeiro</h3>
    <button class="btn btn-danger" data-bs-toggle="modal" data-bs-target="#modalSaida">Nova Saída</button>
</div>
<ul class="nav nav-pills mb-4" role="tablist">
  <li class="nav-item"><button class="nav-link active" data-bs-toggle="pill" data-bs-target="#pills-saidas" type="button">Saídas</button></li>
  <li class="nav-item"><button class="nav-link" data-bs-toggle="pill" data-bs-target="#pills-entradas" type="button">Entradas</button></li>
</ul>
<div class="tab-content">
  <div class="tab-pane fade show active" id="pills-saidas">
    <div class="table-container">
        <table class="table align-middle">
            <thead class="table-danger"><tr><th>Data</th><th>Descrição</th><th>Valor</th><th>Ações</th></tr></thead>
            <tbody>
                {% for f in lancamentos if f.type == 'saida' %}
                <tr>
                    <td>{{ f.due_date.strftime('%d/%m/%Y') }}</td>
                    <td>{{ f.description }} <br><small class="text-muted">{{ f.category }}</small></td>
                    <td class="text-danger">- R$ {{ "%.2f"|format(f.amount) }}</td>
                    <td><a href="{{ url_for('excluir_financeiro', id=f.id) }}" class="text-muted"><i class="fas fa-trash"></i></a></td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
  </div>
  <div class="tab-pane fade" id="pills-entradas">
    <div class="table-container">
        <table class="table align-middle">
            <thead class="table-success"><tr><th>Data</th><th>Descrição</th><th>Valor</th><th>Ações</th></tr></thead>
            <tbody>
                {% for f in lancamentos if f.type == 'entrada' %}
                <tr>
                    <td>{{ f.due_date.strftime('%d/%m/%Y') }}</td>
                    <td>{{ f.description }}</td>
                    <td class="text-success">+ R$ {{ "%.2f"|format(f.amount) }}</td>
                    <td><a href="{{ url_for('excluir_financeiro', id=f.id) }}" class="text-muted"><i class="fas fa-trash"></i></a></td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
  </div>
</div>
<div class="modal fade" id="modalSaida" tabindex="-1">
    <div class="modal-dialog">
        <form action="{{ url_for('add_financeiro') }}" method="POST" class="modal-content">
            <div class="modal-header"><h5>Lançar Nova Despesa</h5></div>
            <div class="modal-body">
                <input type="text" name="description" class="form-control mb-3" placeholder="Descrição" required>
                <select name="category" class="form-select mb-3"><option>Compras Mercado</option><option>Utensílios</option><option>Bebidas</option><option>Geral</option></select>
                <input type="number" step="0.01" name="amount" class="form-control mb-3" placeholder="Valor" required>
                <input type="date" name="due_date" class="form-control mb-3" value="{{ data_hoje }}" required>
            </div>
            <div class="modal-footer"><button type="submit" class="btn btn-danger">Confirmar</button></div>
        </form>
    </div>
</div>
{% endblock %}
"""

CLIENTES_HTML = """
{% extends "base" %}
{% block content %}
<div class="d-flex justify-content-between mb-4"><h3>Meus Clientes</h3><button class="btn btn-primary-blue" data-bs-toggle="modal" data-bs-target="#modalCliente">Novo Cliente</button></div>
<div class="table-container">
    <table class="table align-middle">
        <thead><tr><th>Nome</th><th>Telefone</th><th>Por</th><th>Ações</th></tr></thead>
        <tbody>
            {% for c in clientes if not c.is_deleted %}
            <tr><td>{{ c.name }}</td><td>{{ c.phone }}</td><td>{{ c.created_by }}</td>
            <td><a href="{{ url_for('excluir_cliente', id=c.id) }}" class="text-danger" onclick="return confirm('Mover para lixeira?')"><i class="fas fa-trash"></i></a></td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>
<div class="modal fade" id="modalCliente" tabindex="-1">
    <div class="modal-dialog"><form action="{{ url_for('add_cliente') }}" method="POST" class="modal-content">
        <div class="modal-header"><h5>Cadastrar Cliente</h5></div>
        <div class="modal-body">
            <input type="text" name="name" class="form-control mb-3" placeholder="Nome" required>
            <input type="text" name="phone" class="form-control mb-3" placeholder="Telefone">
            <input type="text" name="address" class="form-control mb-3" placeholder="Endereço">
        </div>
        <div class="modal-footer"><button type="submit" class="btn btn-primary">Salvar</button></div>
    </form></div>
</div>
{% endblock %}
"""

SERVICOS_HTML = """
{% extends "base" %}
{% block content %}
<div class="d-flex justify-content-between mb-4"><h3>Serviços de Bar</h3><button class="btn btn-primary-blue" data-bs-toggle="modal" data-bs-target="#modalServico">Novo Pack</button></div>
<div class="row g-4">
    {% for s in servicos %}<div class="col-md-4"><div class="card h-100 shadow-sm"><div class="card-body">
    <h5 class="fw-bold">{{ s.name }}</h5><p class="text-muted small">{{ s.description }}</p><h4 class="text-primary">R$ {{ "%.2f"|format(s.price) }}</h4>
    </div></div></div>{% endfor %}
</div>
<div class="modal fade" id="modalServico" tabindex="-1">
    <div class="modal-dialog"><form action="{{ url_for('add_servico') }}" method="POST" class="modal-content">
        <div class="modal-header"><h5>Novo Pack</h5></div>
        <div class="modal-body">
            <input type="text" name="name" class="form-control mb-3" placeholder="Nome" required>
            <textarea name="description" class="form-control mb-3" placeholder="Descrição"></textarea>
            <input type="number" step="0.01" name="price" class="form-control mb-3" placeholder="Preço" required>
        </div>
        <div class="modal-footer"><button type="submit" class="btn btn-primary">Criar</button></div>
    </form></div>
</div>
{% endblock %}
"""

LOGIN_HTML = """
<!DOCTYPE html><html><head><meta charset="UTF-8"><title>Login</title><link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body { background: #0A192F; display: flex; align-items: center; justify-content: center; height: 100vh; } .card { width: 350px; padding: 20px; }</style>
</head><body><div class="card text-center"><h4 class="mb-4">NEW FÊNIX</h4>
<form method="POST"><input type="text" name="username" class="form-control mb-2" placeholder="Usuário" required><input type="password" name="password" class="form-control mb-3" placeholder="Senha" required><button type="submit" class="btn btn-primary w-100">Entrar</button></form>
</div></body></html>
"""


# ==========================================
# LÓGICA FLASK E ROTAS
# ==========================================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


app.jinja_loader = DictLoader({
    'base': BASE_HTML, 'dashboard': DASHBOARD_HTML, 'clientes': CLIENTES_HTML,
    'financeiro': FINANCEIRO_HTML, 'vendas': VENDAS_HTML, 'servicos': SERVICOS_HTML,
    'login': LOGIN_HTML, 'relatorio_impressao': RELATORIO_IMPRESSAO_HTML
})


@app.route('/')
@login_required
def dashboard():
    total_vendas = db.session.query(func.sum(Sale.total_amount)).filter(Sale.status == 'Contrato Fechado').scalar() or 0
    total_recebido = db.session.query(func.sum(Payment.amount)).scalar() or 0
    total_despesas = db.session.query(func.sum(Finance.amount)).filter_by(type='saida').scalar() or 0
    total_pendente = total_vendas - total_recebido

    count_clientes = Client.query.filter_by(is_deleted=False).count()
    count_contratos = Sale.query.filter_by(status='Contrato Fechado').count()
    count_orcamentos = Sale.query.filter_by(status='Orçamento').count()

    eventos_db = Sale.query.filter(Sale.event_date >= datetime.date.today(),
                                   Sale.status == 'Contrato Fechado').order_by(Sale.event_date).all()
    proximos_eventos = {}
    for ev in eventos_db:
        d_key = ev.event_date.strftime('%d/%m/%Y')
        if d_key not in proximos_eventos: proximos_eventos[d_key] = []
        proximos_eventos[d_key].append(ev)

    labels, data = [], []
    for i in range(6, -1, -1):
        d = datetime.date.today() - datetime.timedelta(days=i)
        labels.append(d.strftime('%d/%m'))
        v = db.session.query(func.sum(Sale.total_amount)).filter(func.date(Sale.date) == d).scalar() or 0
        data.append(float(v))

    return render_template_string(DASHBOARD_HTML, company=COMPANY_DATA,
                                  total_vendas=total_vendas, total_recebido=total_recebido,
                                  total_despesas=total_despesas, total_pendente=total_pendente,
                                  count_clientes=count_clientes, count_contratos=count_contratos,
                                  count_orcamentos=count_orcamentos, proximos_eventos=proximos_eventos,
                                  chart_labels=json.dumps(labels), chart_data=json.dumps(data))


@app.route('/gerar_relatorio', methods=['POST'])
@login_required
def gerar_relatorio():
    inicio_str = request.form.get('data_inicio')
    fim_str = request.form.get('data_fim')
    inicio = datetime.datetime.strptime(inicio_str, '%Y-%m-%d').date()
    fim = datetime.datetime.strptime(fim_str, '%Y-%m-%d').date()

    entradas = Finance.query.filter(Finance.type == 'entrada', Finance.due_date >= inicio,
                                    Finance.due_date <= fim).all()
    saidas = Finance.query.filter(Finance.type == 'saida', Finance.due_date >= inicio, Finance.due_date <= fim).all()
    novos_clientes = Client.query.filter(func.date(Client.created_at) >= inicio,
                                         func.date(Client.created_at) <= fim).all()

    total_e = sum(f.amount for f in entradas)
    total_s = sum(f.amount for f in saidas)

    return render_template_string(RELATORIO_IMPRESSAO_HTML,
                                  company=COMPANY_DATA,
                                  entradas=entradas, saidas=saidas, novos_clientes=novos_clientes,
                                  total_e=total_e, total_s=total_s,
                                  inicio=inicio.strftime('%d/%m/%Y'),
                                  fim=fim.strftime('%d/%m/%Y'),
                                  hoje=datetime.datetime.now().strftime('%d/%m/%Y %H:%M'))


@app.route('/vendas')
@login_required
def vendas():
    q, d = request.args.get('q', ''), request.args.get('d', '')
    query = Sale.query.join(Client)
    if q: query = query.filter(Client.name.ilike(f"%{q}%"))
    if d:
        try:
            query = query.filter(Sale.event_date == datetime.datetime.strptime(d, '%Y-%m-%d').date())
        except:
            pass

    return render_template_string(VENDAS_HTML, company=COMPANY_DATA,
                                  vendas=query.order_by(Sale.event_date.desc()).all(),
                                  clientes=Client.query.filter_by(is_deleted=False).all(),
                                  servicos=Service.query.all(),
                                  query_search=q, date_search=d)


@app.route('/add_venda', methods=['POST'])
@login_required
def add_venda():
    entrada = float(request.form.get('entrada', 0))
    client_name = request.form.get('client_name')
    client = Client.query.filter_by(name=client_name, is_deleted=False).first()
    if not client:
        flash(f'Cliente "{client_name}" não encontrado.', 'danger')
        return redirect(url_for('vendas'))

    v = Sale(client_id=client.id, service_id=request.form['service_id'],
             event_date=datetime.datetime.strptime(request.form['event_date'], '%Y-%m-%d').date(),
             total_amount=float(request.form['total_amount']),
             status=request.form.get('status', 'Contrato Fechado'),
             created_by=current_user.username)
    db.session.add(v);
    db.session.flush()

    if entrada > 0:
        p = Payment(sale_id=v.id, amount=entrada, method='Entrada no Ato', created_by=current_user.username)
        f = Finance(type='entrada', description=f"Entrada Contrato {v.client.name}", amount=entrada,
                    created_by=current_user.username)
        db.session.add(p);
        db.session.add(f)

    db.session.commit();
    flash('Registro efetuado!', 'success')
    return redirect(url_for('vendas'))


@app.route('/add_pagamento', methods=['POST'])
@login_required
def add_pagamento():
    p = Payment(sale_id=request.form['sale_id'], amount=float(request.form['amount']),
                method=request.form['method'], created_by=current_user.username)
    f = Finance(type='entrada', description=f"Receb. Parcela de {p.sale.client.name}",
                amount=p.amount, created_by=current_user.username)
    db.session.add(p);
    db.session.add(f);
    db.session.commit()
    flash('Pagamento registado!', 'success');
    return redirect(url_for('vendas'))


@app.route('/clientes')
@login_required
def clientes():
    return render_template_string(CLIENTES_HTML, company=COMPANY_DATA, clientes=Client.query.all())


@app.route('/add_cliente', methods=['POST'])
@login_required
def add_cliente():
    c = Client(name=request.form['name'], phone=request.form['phone'], address=request.form['address'],
               created_by=current_user.username)
    db.session.add(c);
    db.session.commit();
    flash('Cliente cadastrado!', 'success');
    return redirect(url_for('clientes'))


@app.route('/financeiro')
@login_required
def financeiro():
    lancamentos = Finance.query.order_by(Finance.due_date.desc()).all()
    return render_template_string(FINANCEIRO_HTML, company=COMPANY_DATA, lancamentos=lancamentos,
                                  data_hoje=datetime.date.today().strftime('%Y-%m-%d'))


@app.route('/add_financeiro', methods=['POST'])
@login_required
def add_financeiro():
    f = Finance(type='saida', description=request.form['description'], category=request.form.get('category', 'Geral'),
                amount=float(request.form['amount']),
                due_date=datetime.datetime.strptime(request.form['due_date'], '%Y-%m-%d').date(),
                created_by=current_user.username)
    db.session.add(f);
    db.session.commit();
    flash('Gasto registrado!', 'warning');
    return redirect(url_for('financeiro'))


@app.route('/servicos')
@login_required
def servicos():
    return render_template_string(SERVICOS_HTML, company=COMPANY_DATA, servicos=Service.query.all())


@app.route('/add_servico', methods=['POST'])
@login_required
def add_servico():
    s = Service(name=request.form['name'], description=request.form['description'], price=float(request.form['price']),
                created_by=current_user.username)
    db.session.add(s);
    db.session.commit();
    return redirect(url_for('servicos'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password_hash, request.form['password']):
            login_user(user);
            return redirect(url_for('dashboard'))
        flash('Usuário ou senha incorretos.', 'danger')
    return render_template_string(LOGIN_HTML, company=COMPANY_DATA)


@app.route('/logout')
@login_required
def logout():
    logout_user();
    return redirect(url_for('login'))


@app.route('/excluir_venda/<int:id>')
@login_required
def excluir_venda(id):
    db.session.delete(Sale.query.get_or_404(id));
    db.session.commit();
    return redirect(url_for('vendas'))


@app.route('/excluir_cliente/<int:id>')
@login_required
def excluir_cliente(id):
    c = Client.query.get_or_404(id);
    c.is_deleted = True;
    db.session.commit();
    return redirect(url_for('clientes'))


@app.route('/excluir_financeiro/<int:id>')
@login_required
def excluir_financeiro(id):
    db.session.delete(Finance.query.get_or_404(id));
    db.session.commit();
    return redirect(url_for('financeiro'))


# ==========================================
# INICIALIZAÇÃO E MIGRAÇÃO AUTOMÁTICA
# ==========================================

def migrate_database():
    with app.app_context():
        tables_columns = {
            'client': ['created_by', 'is_deleted'],
            'service': ['created_by'],
            'sale': ['created_by'],
            'payment': ['created_by'],
            'finance': ['created_by']
        }
        for table, columns in tables_columns.items():
            for col in columns:
                try:
                    if col == 'is_deleted':
                        db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} BOOLEAN DEFAULT 0"))
                    else:
                        db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} VARCHAR(50)"))
                    db.session.commit()
                except Exception:
                    db.session.rollback()


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        migrate_database()
        equipa = ['programador', 'brenda', 'fabiana', 'samyr']
        for nome in equipa:
            if not User.query.filter_by(username=nome).first():
                u = User(username=nome, password_hash=generate_password_hash(f'{nome}123'))
                db.session.add(u)
        db.session.commit()
    app.run(debug=True)