import os
import re
import psycopg2
from psycopg2.extras import RealDictCursor
from nicegui import app, ui

app.add_static_files('/static', '.')

PORT = int(os.getenv('PORT', '8080'))

DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://neondb_owner:npg_0hKgv8FNPuoC@ep-bold-frog-bc570g4q-pooler.c-16.us-east-1.aws.neon.tech/neondb?sslmode=require'
)

ANOS_PCA = ['2025', '2026', '2027', '2028']

TIPOS_MATERIAL = ['Consumo', 'Permanente']
TIPOS_TIC = ['Serviços de TIC', 'Materiais de TIC']
PRIORIDADES = ['baixo', 'Médio', 'Alto']
SIM_NAO = ['Não', 'Sim']


def get_db_connection():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def inicializar_banco():
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS pca_materiais (
                id SERIAL PRIMARY KEY,
                ano_pca VARCHAR(4) NOT NULL,
                num_item VARCHAR(30) DEFAULT '',
                tipo_item VARCHAR(50) DEFAULT 'Consumo',
                subitem VARCHAR(150) DEFAULT '',
                codigo_catmat VARCHAR(100) DEFAULT '',
                descricao TEXT NOT NULL,
                unidade_fornecimento VARCHAR(50) DEFAULT '',
                quantidade NUMERIC(15, 2) DEFAULT 0.00,
                valor_unitario NUMERIC(15, 2) DEFAULT 0.00,
                valor_total NUMERIC(15, 2) DEFAULT 0.00,
                recursos_externos VARCHAR(20) DEFAULT 'Não',
                acao_orcamentaria TEXT DEFAULT '',
                grau_prioridade VARCHAR(30) DEFAULT 'baixo',
                data_desejada VARCHAR(30) DEFAULT '',
                renovacao_contrato VARCHAR(20) DEFAULT 'Não',
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS pca_servicos_tic (
                id SERIAL PRIMARY KEY,
                ano_pca VARCHAR(4) NOT NULL,
                num_item VARCHAR(30) DEFAULT '',
                tipo_item VARCHAR(50) DEFAULT 'Serviços de TIC',
                subitem VARCHAR(150) DEFAULT '',
                codigo_catmat VARCHAR(100) DEFAULT '',
                descricao TEXT NOT NULL,
                valor_estimado NUMERIC(15, 2) DEFAULT 0.00,
                valor_orcamentario NUMERIC(15, 2) DEFAULT 0.00,
                recursos_externos VARCHAR(20) DEFAULT 'Não',
                acao_orcamentaria TEXT DEFAULT '',
                grau_prioridade VARCHAR(30) DEFAULT 'Alto',
                justificativa TEXT DEFAULT '',
                data_desejada VARCHAR(30) DEFAULT '',
                renovacao_contrato VARCHAR(20) DEFAULT 'Não',
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f'Erro ao inicializar o banco de dados: {e}')


def moeda_para_float(texto):
    if isinstance(texto, (int, float)):
        return float(texto)
    digitos = re.sub(r'\D', '', str(texto or ''))
    if not digitos:
        return 0.0
    return int(digitos) / 100.0


def numero_para_float(texto):
    if isinstance(texto, (int, float)):
        return float(texto)
    s = str(texto or '').strip().replace(' ', '')
    if not s:
        return 0.0
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.')
    elif ',' in s:
        s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return 0.0


def float_para_moeda(valor_float):
    val = float(valor_float or 0.0)
    return f'R$ {val:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def formatar_moeda_calculadora(valor_str):
    return float_para_moeda(moeda_para_float(valor_str))


def formatar_pct(parte: float, total: float) -> str:
    if total <= 0.0:
        return '0%'
    pct = (parte / total) * 100.0
    return f'{pct:.2f}%'.replace('.', ',')


inicializar_banco()


@ui.page('/')
def pca_page():
    ui.colors(primary='#1e3a8a')

    # Cabeçalho
    with ui.header().classes('bg-blue-950 text-white p-4 flex justify-between items-center shadow-lg'):
        with ui.row().classes('items-center gap-3'):
            ui.icon('assignment', size='32px').classes('text-blue-300')
            ui.label('Procuradoria do Município').classes('text-2xl font-bold tracking-wide')

        ui.button(
            'Voltar ao Portal',
            on_click=lambda: ui.open('https://portal-sistemas-procuradoria.onrender.com')
        ).classes('bg-blue-800 text-white text-sm')

    with ui.column().classes('w-full p-6 max-w-7xl mx-auto items-center gap-5'):

        # Título e seletor de exercício PCA
        with ui.column().classes('text-center w-full items-center'):
            ui.label('Plano de Contratações Anual (PCA)').classes('text-3xl font-extrabold text-gray-800 mb-1')
            ui.label('Resumo do plano e desdobramentos de Materiais e Serviços de TIC').classes(
                'text-sm text-gray-600 mb-2'
            )

            with ui.row().classes('items-center gap-3 my-1'):
                ui.label('Ano do PCA:').classes('text-base font-bold text-gray-700')
                select_ano = ui.select(
                    ANOS_PCA,
                    value='2026',
                    on_change=lambda _: recarregar_tudo()
                ).classes('w-32').props('outlined dense bg-color=white')

        # Resumo do Plano
        with ui.card().classes('w-full p-5 rounded-xl shadow-md border border-blue-100 bg-white'):
            ui.label('Resumo do Plano').classes('text-lg font-bold text-blue-950 mb-3')

            colunas_resumo = [
                {'name': 'tipo_item', 'label': 'Tipo de Item', 'field': 'tipo_item', 'align': 'left'},
                {'name': 'qtd_itens', 'label': 'Quantidade de Itens', 'field': 'qtd_itens', 'align': 'center'},
                {'name': 'pct', 'label': '%', 'field': 'pct', 'align': 'right'},
                {'name': 'valor_total_txt', 'label': 'Valor Total Estimado (R$)', 'field': 'valor_total_txt', 'align': 'right'},
            ]

            tabela_resumo = ui.table(
                columns=colunas_resumo,
                rows=[],
                row_key='tipo_item'
            ).classes('w-full border border-gray-100').props('dense flat bordered')

        # Abas de Desdobramentos do PCA
        with ui.tabs().classes('w-full bg-white rounded-xl shadow-sm border border-gray-200') as tabs:
            tab_materiais = ui.tab('1. Materiais', icon='inventory_2')
            tab_tic = ui.tab('2. Serviços de TIC', icon='computer')

        with ui.tab_panels(tabs, value=tab_materiais).classes('w-full bg-transparent p-0'):

            # =====================================================================
            # ABA 1: MATERIAIS
            # =====================================================================
            with ui.tab_panel(tab_materiais).classes('p-0 flex flex-col gap-4'):
                with ui.card().classes('w-full p-6 rounded-xl shadow-md border border-gray-200 bg-white'):
                    ui.label('Cadastrar Item de Material — Desdobramento PCA').classes(
                        'text-lg font-bold text-gray-800 mb-3'
                    )

                    with ui.column().classes('w-full gap-3'):
                        with ui.row().classes('w-full gap-3 flex-col sm:flex-row'):
                            mat_num = ui.input(label='Nº item:', placeholder='').classes('w-full sm:w-28').props('outlined dense')
                            mat_tipo = ui.select(TIPOS_MATERIAL, label='Tipo de item:', value='Consumo').classes('w-full sm:w-40').props('outlined dense')
                            mat_subitem = ui.input(label='Subitem:', placeholder='').classes('w-full sm:w-48').props('outlined dense')
                            mat_catmat = ui.input(label='Código do Item / Catmat:', placeholder='').classes('w-full sm:w-44').props('outlined dense')
                            mat_unid = ui.input(label='Unidade de fornecimento:', placeholder='').classes('w-full sm:w-40').props('outlined dense')

                        mat_desc = ui.textarea(
                            label='Descrição do objeto:',
                            placeholder=''
                        ).classes('w-full').props('outlined dense autogrow rows=1')

                        with ui.row().classes('w-full gap-3 flex-col sm:flex-row'):
                            mat_qtd = ui.input(label='Quantidade a ser contratada:', value='').classes('w-full sm:w-1/4').props('outlined dense')
                            mat_vunit = ui.input(label='Estimativa do valor unitário R$:', value='').classes('w-full sm:w-1/4').props('outlined dense')
                            mat_vtotal = ui.input(label='Estimativa do Total (R$):', value='').classes('w-full sm:w-1/4').props('outlined dense readonly')
                            mat_rec_ext = ui.select(SIM_NAO, label='Participação de Recursos Externos:', value='Não').classes('w-full sm:w-1/4').props('outlined dense')

                        def recalcular_total_material(_=None):
                            q = numero_para_float(mat_qtd.value)
                            vu = moeda_para_float(mat_vunit.value)
                            mat_vtotal.value = float_para_moeda(q * vu)

                        mat_qtd.on('update:model-value', recalcular_total_material)
                        mat_vunit.on(
                            'update:model-value',
                            lambda e: (
                                setattr(mat_vunit, 'value', formatar_moeda_calculadora(e.args)),
                                recalcular_total_material()
                            )
                        )

                        with ui.row().classes('w-full gap-3 flex-col sm:flex-row'):
                            mat_acao = ui.input(label='Ação Orçamentária:', placeholder='').classes('w-full sm:w-5/12').props('outlined dense')
                            mat_prio = ui.select(PRIORIDADES, label='Grau de Prioridade:', value='baixo').classes('w-full sm:w-2/12').props('outlined dense')
                            mat_data = ui.input(label='Data desejada:', placeholder='').classes('w-full sm:w-3/12').props('outlined dense')
                            mat_renov = ui.select(SIM_NAO, label='Renovação de Contrato:', value='Não').classes('w-full sm:w-2/12').props('outlined dense')

                        def salvar_material():
                            ano_str = select_ano.value
                            if not mat_desc.value.strip():
                                ui.notify('Informe a descrição do objeto!', type='warning')
                                return

                            qtd_val = numero_para_float(mat_qtd.value)
                            vunit_val = moeda_para_float(mat_vunit.value)
                            vtotal_val = qtd_val * vunit_val

                            try:
                                conn = get_db_connection()
                                cur = conn.cursor()
                                cur.execute("""
                                    INSERT INTO pca_materiais (
                                        ano_pca, num_item, tipo_item, subitem, codigo_catmat,
                                        descricao, unidade_fornecimento, quantidade, valor_unitario,
                                        valor_total, recursos_externos, acao_orcamentaria,
                                        grau_prioridade, data_desejada, renovacao_contrato
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                                """, (
                                    ano_str,
                                    (mat_num.value or '').strip(),
                                    mat_tipo.value,
                                    (mat_subitem.value or '').strip(),
                                    (mat_catmat.value or '').strip(),
                                    mat_desc.value.strip(),
                                    (mat_unid.value or '').strip(),
                                    qtd_val,
                                    vunit_val,
                                    vtotal_val,
                                    mat_rec_ext.value,
                                    (mat_acao.value or '').strip(),
                                    mat_prio.value,
                                    (mat_data.value or '').strip(),
                                    mat_renov.value,
                                ))
                                conn.commit()
                                cur.close()
                                conn.close()

                                for campo in (mat_num, mat_subitem, mat_catmat, mat_unid, mat_desc, mat_qtd, mat_vunit, mat_vtotal, mat_acao, mat_data):
                                    campo.value = ''

                                recarregar_tudo()
                                ui.notify('Item de Material salvo no PCA!', type='positive')
                            except Exception as err:
                                ui.notify(f'Erro ao salvar material: {err}', type='negative')

                        with ui.row().classes('w-full justify-end mt-1'):
                            ui.button('Adicionar Material', icon='add', on_click=salvar_material).classes(
                                'bg-blue-900 text-white font-bold py-2 px-6 rounded-lg shadow-md'
                            )

                with ui.card().classes('w-full p-5 rounded-xl shadow-md border border-gray-100 bg-white'):
                    with ui.row().classes('w-full justify-between items-center mb-3'):
                        ui.label('1. Materiais (Duplo clique para Alterar / Excluir)').classes('text-base font-bold text-gray-800')
                        total_mat_label = ui.label('Total Geral (R$): R$ 0,00').classes('text-sm font-extrabold text-blue-950')

                    colunas_mat = [
                        {'name': 'num_item', 'label': 'Nº item', 'field': 'num_item', 'align': 'left'},
                        {'name': 'tipo_item', 'label': 'Tipo de item', 'field': 'tipo_item', 'align': 'left'},
                        {'name': 'subitem', 'label': 'Subitem', 'field': 'subitem', 'align': 'left'},
                        {'name': 'codigo_catmat', 'label': 'Código / Catmat', 'field': 'codigo_catmat', 'align': 'left'},
                        {'name': 'descricao', 'label': 'Descrição do objeto', 'field': 'descricao', 'align': 'left'},
                        {'name': 'unidade_fornecimento', 'label': 'Unidade', 'field': 'unidade_fornecimento', 'align': 'center'},
                        {'name': 'quantidade_txt', 'label': 'Qtd.', 'field': 'quantidade_txt', 'align': 'right'},
                        {'name': 'vunit_txt', 'label': 'Est. Unitário R$', 'field': 'vunit_txt', 'align': 'right'},
                        {'name': 'vtotal_txt', 'label': 'Est. Total (R$)', 'field': 'vtotal_txt', 'align': 'right'},
                        {'name': 'recursos_externos', 'label': 'Rec. Externos', 'field': 'recursos_externos', 'align': 'center'},
                        {'name': 'acao_orcamentaria', 'label': 'Ação Orçamentária', 'field': 'acao_orcamentaria', 'align': 'left'},
                        {'name': 'grau_prioridade', 'label': 'Prioridade', 'field': 'grau_prioridade', 'align': 'center'},
                        {'name': 'data_desejada', 'label': 'Data desejada', 'field': 'data_desejada', 'align': 'center'},
                        {'name': 'renovacao_contrato', 'label': 'Renovação', 'field': 'renovacao_contrato', 'align': 'center'},
                    ]

                    tabela_mat = ui.table(
                        columns=colunas_mat,
                        rows=[],
                        row_key='id'
                    ).classes('w-full cursor-pointer').props('dense bordered')

            # =====================================================================
            # ABA 2: SERVIÇOS DE TIC
            # =====================================================================
            with ui.tab_panel(tab_tic).classes('p-0 flex flex-col gap-4'):
                with ui.card().classes('w-full p-6 rounded-xl shadow-md border border-gray-200 bg-white'):
                    ui.label('Cadastrar Item de TIC — Desdobramento PCA').classes(
                        'text-lg font-bold text-gray-800 mb-3'
                    )

                    with ui.column().classes('w-full gap-3'):
                        with ui.row().classes('w-full gap-3 flex-col sm:flex-row'):
                            tic_num = ui.input(label='Nº Item:', placeholder='').classes('w-full sm:w-28').props('outlined dense')
                            tic_tipo = ui.select(TIPOS_TIC, label='Tipo de Item:', value='Serviços de TIC').classes('w-full sm:w-44').props('outlined dense')
                            tic_subitem = ui.input(label='Subitem:', placeholder='').classes('w-full sm:w-56').props('outlined dense')
                            tic_catmat = ui.input(label='Código do Item / Catmat:', placeholder='').classes('w-full sm:w-44').props('outlined dense')

                        tic_desc = ui.textarea(
                            label='Descrição:',
                            placeholder=''
                        ).classes('w-full').props('outlined dense autogrow rows=1')

                        with ui.row().classes('w-full gap-3 flex-col sm:flex-row'):
                            tic_vest = ui.input(label='Valor Total Estimado para o exercício (R$):', value='').classes('w-full sm:w-1/4').props('outlined dense')
                            tic_vorc = ui.input(label='Valor Orçamentário para o exercício:', value='').classes('w-full sm:w-1/4').props('outlined dense')
                            tic_rec_ext = ui.select(SIM_NAO, label='Participação de Recursos Externos:', value='Não').classes('w-full sm:w-1/4').props('outlined dense')
                            tic_prio = ui.select(PRIORIDADES, label='Grau de Prioridade:', value='Alto').classes('w-full sm:w-1/4').props('outlined dense')

                        tic_vest.on(
                            'update:model-value',
                            lambda e: setattr(tic_vest, 'value', formatar_moeda_calculadora(e.args))
                        )
                        tic_vorc.on(
                            'update:model-value',
                            lambda e: setattr(tic_vorc, 'value', formatar_moeda_calculadora(e.args))
                        )

                        with ui.row().classes('w-full gap-3 flex-col sm:flex-row'):
                            tic_acao = ui.input(label='Ação Orçamentária:', placeholder='').classes('w-full sm:w-6/12').props('outlined dense')
                            tic_data = ui.input(label='Data desejada:', placeholder='').classes('w-full sm:w-3/12').props('outlined dense')
                            tic_renov = ui.select(SIM_NAO, label='Renovação de Contrato:', value='Sim').classes('w-full sm:w-3/12').props('outlined dense')

                        tic_just = ui.textarea(
                            label='Justificativa do Serviço:',
                            placeholder=''
                        ).classes('w-full').props('outlined dense autogrow rows=1')

                        def salvar_tic():
                            ano_str = select_ano.value
                            if not tic_desc.value.strip():
                                ui.notify('Informe a descrição do item de TIC!', type='warning')
                                return

                            vest_val = moeda_para_float(tic_vest.value)
                            vorc_val = moeda_para_float(tic_vorc.value)

                            try:
                                conn = get_db_connection()
                                cur = conn.cursor()
                                cur.execute("""
                                    INSERT INTO pca_servicos_tic (
                                        ano_pca, num_item, tipo_item, subitem, codigo_catmat,
                                        descricao, valor_estimado, valor_orcamentario,
                                        recursos_externos, acao_orcamentaria, grau_prioridade,
                                        justificativa, data_desejada, renovacao_contrato
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                                """, (
                                    ano_str,
                                    (tic_num.value or '').strip(),
                                    tic_tipo.value,
                                    (tic_subitem.value or '').strip(),
                                    (tic_catmat.value or '').strip(),
                                    tic_desc.value.strip(),
                                    vest_val,
                                    vorc_val,
                                    tic_rec_ext.value,
                                    (tic_acao.value or '').strip(),
                                    tic_prio.value,
                                    (tic_just.value or '').strip(),
                                    (tic_data.value or '').strip(),
                                    tic_renov.value,
                                ))
                                conn.commit()
                                cur.close()
                                conn.close()

                                for campo in (tic_num, tic_subitem, tic_catmat, tic_desc, tic_vest, tic_vorc, tic_acao, tic_data, tic_just):
                                    campo.value = ''

                                recarregar_tudo()
                                ui.notify('Item de TIC salvo no PCA!', type='positive')
                            except Exception as err:
                                ui.notify(f'Erro ao salvar item de TIC: {err}', type='negative')

                        with ui.row().classes('w-full justify-end mt-1'):
                            ui.button('Adicionar Item de TIC', icon='add', on_click=salvar_tic).classes(
                                'bg-blue-900 text-white font-bold py-2 px-6 rounded-lg shadow-md'
                            )

                with ui.card().classes('w-full p-5 rounded-xl shadow-md border border-gray-100 bg-white'):
                    with ui.row().classes('w-full justify-between items-center mb-3'):
                        ui.label('2. Serviços de TIC (Duplo clique para Alterar / Excluir)').classes('text-base font-bold text-gray-800')
                        total_tic_label = ui.label('Total Geral (R$): R$ 0,00').classes('text-sm font-extrabold text-blue-950')

                    colunas_tic = [
                        {'name': 'num_item', 'label': 'Nº Item', 'field': 'num_item', 'align': 'left'},
                        {'name': 'tipo_item', 'label': 'Tipo de Item', 'field': 'tipo_item', 'align': 'left'},
                        {'name': 'subitem', 'label': 'Subitem', 'field': 'subitem', 'align': 'left'},
                        {'name': 'codigo_catmat', 'label': 'Código / Catmat', 'field': 'codigo_catmat', 'align': 'left'},
                        {'name': 'descricao', 'label': 'Descrição', 'field': 'descricao', 'align': 'left'},
                        {'name': 'vest_txt', 'label': 'Valor Total Estimado (R$)', 'field': 'vest_txt', 'align': 'right'},
                        {'name': 'vorc_txt', 'label': 'Valor Orçamentário (R$)', 'field': 'vorc_txt', 'align': 'right'},
                        {'name': 'recursos_externos', 'label': 'Rec. Externos', 'field': 'recursos_externos', 'align': 'center'},
                        {'name': 'acao_orcamentaria', 'label': 'Ação Orçamentária', 'field': 'acao_orcamentaria', 'align': 'left'},
                        {'name': 'grau_prioridade', 'label': 'Prioridade', 'field': 'grau_prioridade', 'align': 'center'},
                        {'name': 'justificativa', 'label': 'Justificativa do Serviço', 'field': 'justificativa', 'align': 'left'},
                        {'name': 'data_desejada', 'label': 'Data desejada', 'field': 'data_desejada', 'align': 'center'},
                        {'name': 'renovacao_contrato', 'label': 'Renovação', 'field': 'renovacao_contrato', 'align': 'center'},
                    ]

                    tabela_tic = ui.table(
                        columns=colunas_tic,
                        rows=[],
                        row_key='id'
                    ).classes('w-full cursor-pointer').props('dense bordered')

        # Modal Edição / Exclusão Material
        with ui.dialog() as modal_edit_mat, ui.card().classes('w-full max-w-xl p-6'):
            ui.label('Editar / Excluir Item de Material').classes('text-xl font-bold mb-3 text-gray-800')
            emat_id = ui.input('ID').classes('hidden')
            emat_num = ui.input('Nº item').classes('w-full').props('outlined dense')
            emat_tipo = ui.select(TIPOS_MATERIAL, label='Tipo de item').classes('w-full').props('outlined dense')
            emat_subitem = ui.input('Subitem').classes('w-full').props('outlined dense')
            emat_catmat = ui.input('Código do Item / Catmat').classes('w-full').props('outlined dense')
            emat_unid = ui.input('Unidade de fornecimento').classes('w-full').props('outlined dense')
            emat_desc = ui.textarea('Descrição do objeto').classes('w-full').props('outlined dense autogrow rows=1')
            emat_qtd = ui.input('Quantidade a ser contratada').classes('w-full').props('outlined dense')
            emat_vunit = ui.input('Estimativa do valor unitário R$').classes('w-full').props('outlined dense')
            emat_rec_ext = ui.select(SIM_NAO, label='Participação de Recursos Externos').classes('w-full').props('outlined dense')
            emat_acao = ui.input('Ação Orçamentária').classes('w-full').props('outlined dense')
            emat_prio = ui.select(PRIORIDADES, label='Grau de Prioridade').classes('w-full').props('outlined dense')
            emat_data = ui.input('Data desejada').classes('w-full').props('outlined dense')
            emat_renov = ui.select(SIM_NAO, label='Renovação de Contrato').classes('w-full').props('outlined dense')

            emat_vunit.on('update:model-value', lambda e: setattr(emat_vunit, 'value', formatar_moeda_calculadora(e.args)))

            def salvar_edit_mat():
                q = numero_para_float(emat_qtd.value)
                vu = moeda_para_float(emat_vunit.value)
                vt = q * vu
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute("""
                        UPDATE pca_materiais
                        SET num_item = %s, tipo_item = %s, subitem = %s, codigo_catmat = %s,
                            descricao = %s, unidade_fornecimento = %s, quantidade = %s,
                            valor_unitario = %s, valor_total = %s, recursos_externos = %s,
                            acao_orcamentaria = %s, grau_prioridade = %s, data_desejada = %s,
                            renovacao_contrato = %s
                        WHERE id = %s;
                    """, (
                        (emat_num.value or '').strip(),
                        emat_tipo.value,
                        (emat_subitem.value or '').strip(),
                        (emat_catmat.value or '').strip(),
                        emat_desc.value.strip(),
                        (emat_unid.value or '').strip(),
                        q,
                        vu,
                        vt,
                        emat_rec_ext.value,
                        (emat_acao.value or '').strip(),
                        emat_prio.value,
                        (emat_data.value or '').strip(),
                        emat_renov.value,
                        int(emat_id.value),
                    ))
                    conn.commit()
                    cur.close()
                    conn.close()
                    modal_edit_mat.close()
                    recarregar_tudo()
                    ui.notify('Material atualizado!', type='positive')
                except Exception as err:
                    ui.notify(f'Erro ao atualizar material: {err}', type='negative')

            def excluir_edit_mat():
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute('DELETE FROM pca_materiais WHERE id = %s;', (int(emat_id.value),))
                    conn.commit()
                    cur.close()
                    conn.close()
                    modal_edit_mat.close()
                    recarregar_tudo()
                    ui.notify('Material excluído!', type='negative')
                except Exception as err:
                    ui.notify(f'Erro ao excluir material: {err}', type='negative')

            with ui.row().classes('w-full justify-between mt-4'):
                ui.button('Excluir', color='red', on_click=excluir_edit_mat).classes('text-white')
                with ui.row().classes('gap-2'):
                    ui.button('Cancelar', on_click=modal_edit_mat.close).props('flat')
                    ui.button('Salvar Alterações', color='primary', on_click=salvar_edit_mat)

        def abrir_edit_mat(item):
            emat_id.value = str(item['id'])
            emat_num.value = item.get('num_item', '')
            emat_tipo.value = item.get('tipo_item', 'Consumo')
            emat_subitem.value = item.get('subitem', '')
            emat_catmat.value = item.get('codigo_catmat', '')
            emat_unid.value = item.get('unidade_fornecimento', '')
            emat_desc.value = item.get('descricao', '')
            emat_qtd.value = str(item.get('quantidade', ''))
            emat_vunit.value = float_para_moeda(item.get('valor_unitario', 0.0))
            emat_rec_ext.value = item.get('recursos_externos', 'Não')
            emat_acao.value = item.get('acao_orcamentaria', '')
            emat_prio.value = item.get('grau_prioridade', 'baixo')
            emat_data.value = item.get('data_desejada', '')
            emat_renov.value = item.get('renovacao_contrato', 'Não')
            modal_edit_mat.open()

        tabela_mat.on('row-dblclick', lambda e: abrir_edit_mat(e.args[1]))

        # Modal Edição / Exclusão TIC
        with ui.dialog() as modal_edit_tic, ui.card().classes('w-full max-w-xl p-6'):
            ui.label('Editar / Excluir Item de TIC').classes('text-xl font-bold mb-3 text-gray-800')
            etic_id = ui.input('ID').classes('hidden')
            etic_num = ui.input('Nº Item').classes('w-full').props('outlined dense')
            etic_tipo = ui.select(TIPOS_TIC, label='Tipo de Item').classes('w-full').props('outlined dense')
            etic_subitem = ui.input('Subitem').classes('w-full').props('outlined dense')
            etic_catmat = ui.input('Código do Item / Catmat').classes('w-full').props('outlined dense')
            etic_desc = ui.textarea('Descrição').classes('w-full').props('outlined dense autogrow rows=1')
            etic_vest = ui.input('Valor Total Estimado para o exercício (R$)').classes('w-full').props('outlined dense')
            etic_vorc = ui.input('Valor Orçamentário para o exercício').classes('w-full').props('outlined dense')
            etic_rec_ext = ui.select(SIM_NAO, label='Participação de Recursos Externos').classes('w-full').props('outlined dense')
            etic_acao = ui.input('Ação Orçamentária').classes('w-full').props('outlined dense')
            etic_prio = ui.select(PRIORIDADES, label='Grau de Prioridade').classes('w-full').props('outlined dense')
            etic_just = ui.textarea('Justificativa do Serviço').classes('w-full').props('outlined dense autogrow rows=1')
            etic_data = ui.input('Data desejada').classes('w-full').props('outlined dense')
            etic_renov = ui.select(SIM_NAO, label='Renovação de Contrato').classes('w-full').props('outlined dense')

            etic_vest.on('update:model-value', lambda e: setattr(etic_vest, 'value', formatar_moeda_calculadora(e.args)))
            etic_vorc.on('update:model-value', lambda e: setattr(etic_vorc, 'value', formatar_moeda_calculadora(e.args)))

            def salvar_edit_tic():
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute("""
                        UPDATE pca_servicos_tic
                        SET num_item = %s, tipo_item = %s, subitem = %s, codigo_catmat = %s,
                            descricao = %s, valor_estimado = %s, valor_orcamentario = %s,
                            recursos_externos = %s, acao_orcamentaria = %s, grau_prioridade = %s,
                            justificativa = %s, data_desejada = %s, renovacao_contrato = %s
                        WHERE id = %s;
                    """, (
                        (etic_num.value or '').strip(),
                        etic_tipo.value,
                        (etic_subitem.value or '').strip(),
                        (etic_catmat.value or '').strip(),
                        etic_desc.value.strip(),
                        moeda_para_float(etic_vest.value),
                        moeda_para_float(etic_vorc.value),
                        etic_rec_ext.value,
                        (etic_acao.value or '').strip(),
                        etic_prio.value,
                        (etic_just.value or '').strip(),
                        (etic_data.value or '').strip(),
                        etic_renov.value,
                        int(etic_id.value),
                    ))
                    conn.commit()
                    cur.close()
                    conn.close()
                    modal_edit_tic.close()
                    recarregar_tudo()
                    ui.notify('Item de TIC atualizado!', type='positive')
                except Exception as err:
                    ui.notify(f'Erro ao atualizar item de TIC: {err}', type='negative')

            def excluir_edit_tic():
                try:
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute('DELETE FROM pca_servicos_tic WHERE id = %s;', (int(etic_id.value),))
                    conn.commit()
                    cur.close()
                    conn.close()
                    modal_edit_tic.close()
                    recarregar_tudo()
                    ui.notify('Item de TIC excluído!', type='negative')
                except Exception as err:
                    ui.notify(f'Erro ao excluir item de TIC: {err}', type='negative')

            with ui.row().classes('w-full justify-between mt-4'):
                ui.button('Excluir', color='red', on_click=excluir_edit_tic).classes('text-white')
                with ui.row().classes('gap-2'):
                    ui.button('Cancelar', on_click=modal_edit_tic.close).props('flat')
                    ui.button('Salvar Alterações', color='primary', on_click=salvar_edit_tic)

        def abrir_edit_tic(item):
            etic_id.value = str(item['id'])
            etic_num.value = item.get('num_item', '')
            etic_tipo.value = item.get('tipo_item', 'Serviços de TIC')
            etic_subitem.value = item.get('subitem', '')
            etic_catmat.value = item.get('codigo_catmat', '')
            etic_desc.value = item.get('descricao', '')
            etic_vest.value = float_para_moeda(item.get('valor_estimado', 0.0))
            etic_vorc.value = float_para_moeda(item.get('valor_orcamentario', 0.0))
            etic_rec_ext.value = item.get('recursos_externos', 'Não')
            etic_acao.value = item.get('acao_orcamentaria', '')
            etic_prio.value = item.get('grau_prioridade', 'Alto')
            etic_just.value = item.get('justificativa', '')
            etic_data.value = item.get('data_desejada', '')
            etic_renov.value = item.get('renovacao_contrato', 'Sim')
            modal_edit_tic.open()

        tabela_tic.on('row-dblclick', lambda e: abrir_edit_tic(e.args[1]))

        def recarregar_tudo():
            ano_str = select_ano.value
            try:
                conn = get_db_connection()
                cur = conn.cursor()

                cur.execute("""
                    SELECT * FROM pca_materiais
                    WHERE ano_pca = %s
                    ORDER BY id ASC;
                """, (ano_str,))
                mats = cur.fetchall()

                cur.execute("""
                    SELECT * FROM pca_servicos_tic
                    WHERE ano_pca = %s
                    ORDER BY id ASC;
                """, (ano_str,))
                tics = cur.fetchall()

                cur.close()
                conn.close()
            except Exception as err:
                ui.notify(f'Erro ao carregar dados do PCA: {err}', type='negative')
                mats = []
                tics = []

            # Totais por tipo para o Resumo do Plano
            qtd_perm = sum(1 for m in mats if m['tipo_item'] == 'Permanente')
            val_perm = sum(float(m['valor_total'] or 0.0) for m in mats if m['tipo_item'] == 'Permanente')

            qtd_cons = sum(1 for m in mats if m['tipo_item'] != 'Permanente')
            val_cons = sum(float(m['valor_total'] or 0.0) for m in mats if m['tipo_item'] != 'Permanente')

            qtd_tic_srv = sum(1 for t in tics if t['tipo_item'] != 'Materiais de TIC')
            val_tic_srv = sum(float(t['valor_estimado'] or 0.0) for t in tics if t['tipo_item'] != 'Materiais de TIC')

            qtd_tic_mat = sum(1 for t in tics if t['tipo_item'] == 'Materiais de TIC')
            val_tic_mat = sum(float(t['valor_estimado'] or 0.0) for t in tics if t['tipo_item'] == 'Materiais de TIC')

            qtd_total = len(mats) + len(tics)
            val_total = val_perm + val_cons + val_tic_srv + val_tic_mat

            resumo_rows = [
                {
                    'tipo_item': 'Permanente',
                    'qtd_itens': qtd_perm,
                    'pct': formatar_pct(val_perm, val_total),
                    'valor_total_txt': float_para_moeda(val_perm),
                },
                {
                    'tipo_item': 'Consumo',
                    'qtd_itens': qtd_cons,
                    'pct': formatar_pct(val_cons, val_total),
                    'valor_total_txt': float_para_moeda(val_cons),
                },
                {
                    'tipo_item': 'Não Continuado',
                    'qtd_itens': 0,
                    'pct': '0%',
                    'valor_total_txt': float_para_moeda(0.0),
                },
                {
                    'tipo_item': 'Continuado',
                    'qtd_itens': 0,
                    'pct': '0%',
                    'valor_total_txt': float_para_moeda(0.0),
                },
                {
                    'tipo_item': 'Serviço de Engenharia (-)',
                    'qtd_itens': 0,
                    'pct': '0%',
                    'valor_total_txt': float_para_moeda(0.0),
                },
                {
                    'tipo_item': 'Serviços de TIC',
                    'qtd_itens': qtd_tic_srv,
                    'pct': formatar_pct(val_tic_srv, val_total),
                    'valor_total_txt': float_para_moeda(val_tic_srv),
                },
                {
                    'tipo_item': 'Materiais de TIC',
                    'qtd_itens': qtd_tic_mat,
                    'pct': formatar_pct(val_tic_mat, val_total),
                    'valor_total_txt': float_para_moeda(val_tic_mat),
                },
                {
                    'tipo_item': 'Total Geral',
                    'qtd_itens': qtd_total,
                    'pct': '100%' if val_total > 0 else '0%',
                    'valor_total_txt': float_para_moeda(val_total),
                },
            ]
            tabela_resumo.rows = resumo_rows
            tabela_resumo.update()

            total_mat_label.text = f'Total Geral (R$): {float_para_moeda(val_perm + val_cons)}'
            tabela_mat.rows = [
                {
                    **dict(m),
                    'quantidade_txt': f"{float(m['quantidade'] or 0.0):g}".replace('.', ','),
                    'vunit_txt': float_para_moeda(m['valor_unitario']),
                    'vtotal_txt': float_para_moeda(m['valor_total']),
                }
                for m in mats
            ]
            tabela_mat.update()

            total_tic_label.text = f'Total Geral (R$): {float_para_moeda(val_tic_srv + val_tic_mat)}'
            tabela_tic.rows = [
                {
                    **dict(t),
                    'vest_txt': float_para_moeda(t['valor_estimado']),
                    'vorc_txt': float_para_moeda(t['valor_orcamentario']),
                }
                for t in tics
            ]
            tabela_tic.update()

        recarregar_tudo()

    with ui.footer().classes('bg-gray-100 text-gray-600 p-4 text-center text-sm border-t mt-12'):
        ui.label('Prefeitura Municipal de Francisco Morato — Procuradoria do Município © 2026')


if __name__ in {'__main__', '__mp_main__'}:
    ui.run(host='0.0.0.0', port=PORT, reload=False)
