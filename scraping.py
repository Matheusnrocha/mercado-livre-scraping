import json
import time
import tkinter as tk
from tkinter import ttk, messagebox

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


ARQUIVO_JSON = "resultado.json"
URL_ML = "https://www.mercadolivre.com.br/"


def iniciar_driver():
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )

    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )

    return driver


def texto_seguro(elemento, xpath_relativo):
    try:
        return elemento.find_element(By.XPATH, xpath_relativo).text.strip()
    except:
        return ""


def atributo_seguro(elemento, xpath_relativo, atributo):
    try:
        return elemento.find_element(By.XPATH, xpath_relativo).get_attribute(atributo)
    except:
        return ""


def formatar_preco(preco_inteiro, preco_centavos):
    if not preco_inteiro:
        return ""

    preco = f"R$ {preco_inteiro}"
    if preco_centavos:
        preco += f",{preco_centavos}"
    return preco


def coletar_cards_validos(driver):
    cards = driver.find_elements(
        By.XPATH,
        "//li[contains(@class,'ui-search-layout__item')]"
    )

    produtos = []

    for card in cards:
        try:
            titulo = texto_seguro(
                card,
                ".//h3[contains(@class,'poly-component__title') or contains(@class,'ui-search-item__title')]"
            )

            link = atributo_seguro(
                card,
                ".//a[contains(@href, '/MLB-') or contains(@class,'poly-component__title') or contains(@class,'ui-search-link')]",
                "href"
            )

            if not titulo or not link:
                continue

            try:
                bloco_preco = card.find_element(
                    By.XPATH,
                    ".//div[contains(@class,'poly-price__current')] | .//div[contains(@class,'ui-search-price__second-line')]"
                )
            except:
                bloco_preco = None

            preco_inteiro = ""
            preco_centavos = ""

            if bloco_preco:
                preco_inteiro = texto_seguro(
                    bloco_preco,
                    ".//span[contains(@class,'andes-money-amount__fraction')]"
                )
                preco_centavos = texto_seguro(
                    bloco_preco,
                    ".//span[contains(@class,'andes-money-amount__cents')]"
                )

            preco = formatar_preco(preco_inteiro, preco_centavos)

            frete = texto_seguro(
                card,
                ".//*[contains(text(),'Frete grátis')]"
            )

            produtos.append({
                "titulo": titulo,
                "preco": preco,
                "frete": frete,
                "link": link
            })

        except:
            continue

    return produtos[:5]


def buscar_primeiro_texto(driver, lista_xpaths):
    for xp in lista_xpaths:
        try:
            elementos = driver.find_elements(By.XPATH, xp)
            for el in elementos:
                texto = el.text.strip()
                if texto:
                    return texto
        except:
            continue
    return ""


def extrair_condicao(driver):
    candidatos = [
        "//span[contains(text(),'Novo')]",
        "//span[contains(text(),'Usado')]",
        "//span[contains(text(),'Recondicionado')]",
        "//div[contains(@class,'ui-pdp-subtitle')]//span",
        "//div[contains(@class,'ui-pdp-header__subtitle')]//span",
        "//*[contains(text(),'novo') or contains(text(),'usado') or contains(text(),'recondicionado')]"
    ]

    texto = buscar_primeiro_texto(driver, candidatos)
    texto_lower = texto.lower()

    if "novo" in texto_lower:
        return "Novo"
    if "usado" in texto_lower:
        return "Usado"
    if "recondicionado" in texto_lower:
        return "Recondicionado"

    return texto


def extrair_data_entrega(driver):
    candidatos = [
        "//*[contains(text(),'Chegará')]",
        "//*[contains(text(),'receba')]",
        "//*[contains(text(),'Receba')]",
        "//*[contains(text(),'Entrega')]",
        "//*[contains(text(),'entrega')]",
        "//*[contains(text(),'amanhã')]",
        "//*[contains(text(),'hoje')]"
    ]
    return buscar_primeiro_texto(driver, candidatos)


def extrair_full(driver):
    candidatos = [
        "//*[contains(text(),'FULL')]",
        "//*[contains(text(),'Full')]",
        "//*[contains(text(),'Mercado Livre Full')]"
    ]
    texto = buscar_primeiro_texto(driver, candidatos)
    return "Sim" if texto else "Não"


def extrair_estoque(driver):
    candidatos = [
        "//*[contains(text(),'disponíveis')]",
        "//*[contains(text(),'disponível')]",
        "//*[contains(text(),'Último disponível')]",
        "//*[contains(text(),'último disponível')]",
        "//*[contains(text(),'Estoque disponível')]"
    ]
    return buscar_primeiro_texto(driver, candidatos)


def extrair_forma_pagamento(driver):
    candidatos = [
        "//*[contains(text(),'Parcelamento sem juros')]",
        "//*[contains(text(),'parcelamento sem juros')]",
        "//*[contains(text(),'sem juros')]",
        "//*[contains(text(),'em 10x')]",
        "//*[contains(text(),'em 12x')]",
        "//*[contains(text(),'Pix')]",
        "//*[contains(text(),'cartão')]",
        "//*[contains(text(),'Cartão')]"
    ]
    return buscar_primeiro_texto(driver, candidatos)


def extrair_detalhes_produto(driver, url):
    wait = WebDriverWait(driver, 15)

    detalhes = {
        "avaliacao": "",
        "total_avaliacoes": "",
        "loja": "",
        "reputacao": "",
        "condicao": "",
        "data_entrega": "",
        "full": "Não",
        "estoque": "",
        "forma_pagamento": ""
    }

    try:
        driver.get(url)
        time.sleep(2)

        try:
            wait.until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
        except:
            pass

        detalhes["avaliacao"] = buscar_primeiro_texto(driver, [
            "//span[contains(@class,'ui-pdp-review__rating')]",
            "//p[contains(@class,'ui-pdp-reviews__rating')]",
            "//span[contains(@class,'poly-reviews__rating')]"
        ])

        detalhes["total_avaliacoes"] = buscar_primeiro_texto(driver, [
            "//span[contains(@class,'ui-pdp-review__amount')]",
            "//p[contains(@class,'ui-pdp-review__amount')]",
            "//span[contains(text(),'avaliações')]",
            "//span[contains(text(),'opiniões')]"
        ])

        detalhes["loja"] = buscar_primeiro_texto(driver, [
            "//a[contains(@class,'ui-pdp-seller__link-trigger')]",
            "//a[contains(@class,'ui-pdp-seller__link')]",
            "//span[contains(@class,'ui-pdp-color--BLACK') and contains(@class,'ui-pdp-family--SEMIBOLD')]",
            "//div[contains(@class,'ui-pdp-seller__header')]//a"
        ])

        detalhes["reputacao"] = buscar_primeiro_texto(driver, [
            "//p[contains(@class,'ui-pdp-seller__status-info__title')]",
            "//p[contains(@class,'ui-pdp-seller__status-title')]",
            "//span[contains(text(),'Mercado Líder')]",
            "//span[contains(text(),'Líder')]",
            "//*[contains(text(),'vendidos')]",
            "//*[contains(text(),'vendeu')]"
        ])

        detalhes["condicao"] = extrair_condicao(driver)
        detalhes["data_entrega"] = extrair_data_entrega(driver)
        detalhes["full"] = extrair_full(driver)
        detalhes["estoque"] = extrair_estoque(driver)
        detalhes["forma_pagamento"] = extrair_forma_pagamento(driver)

    except:
        pass

    return detalhes


def pesquisar_produtos(termo_busca):
    driver = iniciar_driver()
    wait = WebDriverWait(driver, 20)

    resultados = []

    try:
        driver.get(URL_ML)

        campo_busca = wait.until(
            EC.presence_of_element_located((By.XPATH, "//input[@name='as_word']"))
        )
        campo_busca.clear()
        campo_busca.send_keys(termo_busca)

        botao_busca = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//button[@type='submit']"))
        )
        botao_busca.click()

        wait.until(
            EC.presence_of_all_elements_located(
                (By.XPATH, "//li[contains(@class,'ui-search-layout__item')]")
            )
        )

        time.sleep(3)

        produtos_base = coletar_cards_validos(driver)

        for produto in produtos_base:
            detalhes = extrair_detalhes_produto(driver, produto["link"])

            resultados.append({
                "titulo": produto.get("titulo", ""),
                "preco": produto.get("preco", ""),
                "loja": detalhes.get("loja", ""),
                "avaliacao": detalhes.get("avaliacao", ""),
                "total_avaliacoes": detalhes.get("total_avaliacoes", ""),
                "reputacao": detalhes.get("reputacao", ""),
                "condicao": detalhes.get("condicao", ""),
                "data_entrega": detalhes.get("data_entrega", ""),
                "full": detalhes.get("full", "Não"),
                "estoque": detalhes.get("estoque", ""),
                "forma_pagamento": detalhes.get("forma_pagamento", ""),
                "frete": produto.get("frete", ""),
                "link": produto.get("link", "")
            })

        with open(ARQUIVO_JSON, "w", encoding="utf-8") as f:
            json.dump(resultados, f, ensure_ascii=False, indent=4)

        return resultados

    finally:
        driver.quit()


def carregar_json():
    try:
        with open(ARQUIVO_JSON, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def preencher_tabela(tree, dados):
    for item in tree.get_children():
        tree.delete(item)

    for produto in dados:
        tree.insert(
            "",
            "end",
            values=(
                produto.get("titulo", ""),
                produto.get("preco", ""),
                produto.get("loja", ""),
                produto.get("avaliacao", ""),
                produto.get("total_avaliacoes", ""),
                produto.get("reputacao", ""),
                produto.get("condicao", ""),
                produto.get("data_entrega", ""),
                produto.get("full", ""),
                produto.get("estoque", ""),
                produto.get("forma_pagamento", ""),
                produto.get("frete", ""),
                produto.get("link", "")
            )
        )


def executar_busca(entrada_busca, tree):
    termo = entrada_busca.get().strip()

    if not termo:
        messagebox.showwarning("Atenção", "Digite um produto para pesquisar.")
        return

    try:
        dados = pesquisar_produtos(termo)
        preencher_tabela(tree, dados)
        messagebox.showinfo("Sucesso", f"Foram encontrados {len(dados)} produtos.")
    except Exception as e:
        messagebox.showerror("Erro", f"Ocorreu um erro:\n{str(e)}")


def criar_interface():
    root = tk.Tk()
    root.title("Pesquisa Mercado Livre")
    root.geometry("1900x700")

    frame_topo = tk.Frame(root)
    frame_topo.pack(fill="x", padx=10, pady=10)

    lbl = tk.Label(frame_topo, text="Produto:")
    lbl.pack(side="left", padx=(0, 5))

    entrada_busca = tk.Entry(frame_topo, width=50)
    entrada_busca.pack(side="left", padx=(0, 10))

    colunas = (
        "titulo",
        "preco",
        "loja",
        "avaliacao",
        "total_avaliacoes",
        "reputacao",
        "condicao",
        "data_entrega",
        "full",
        "estoque",
        "forma_pagamento",
        "frete",
        "link"
    )

    tree = ttk.Treeview(root, columns=colunas, show="headings")
    tree.pack(fill="both", expand=True, padx=10, pady=10)

    tree.heading("titulo", text="Título")
    tree.heading("preco", text="Preço")
    tree.heading("loja", text="Loja")
    tree.heading("avaliacao", text="Avaliação")
    tree.heading("total_avaliacoes", text="Qtd. Avaliações")
    tree.heading("reputacao", text="Reputação")
    tree.heading("condicao", text="Condição")
    tree.heading("data_entrega", text="Entrega")
    tree.heading("full", text="Full")
    tree.heading("estoque", text="Estoque")
    tree.heading("forma_pagamento", text="Pagamento")
    tree.heading("frete", text="Frete")
    tree.heading("link", text="Link")

    tree.column("titulo", width=300)
    tree.column("preco", width=90)
    tree.column("loja", width=150)
    tree.column("avaliacao", width=70)
    tree.column("total_avaliacoes", width=110)
    tree.column("reputacao", width=140)
    tree.column("condicao", width=90)
    tree.column("data_entrega", width=170)
    tree.column("full", width=60)
    tree.column("estoque", width=140)
    tree.column("forma_pagamento", width=170)
    tree.column("frete", width=100)
    tree.column("link", width=280)

    btn_buscar = tk.Button(
        frame_topo,
        text="Pesquisar",
        command=lambda: executar_busca(entrada_busca, tree)
    )
    btn_buscar.pack(side="left")

    root.mainloop()


if __name__ == "__main__":
    criar_interface()