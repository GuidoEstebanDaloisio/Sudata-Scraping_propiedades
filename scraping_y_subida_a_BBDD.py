import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from supabase import create_client
from dotenv import load_dotenv

load_dotenv()  # Carga variables de entorno desde .env

def obtener_urls_anuncios(url_busqueda, cantidad=20):
    # Configura Chrome en modo headless para scraping
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.get(url_busqueda)  # Abre la página con la lista de terrenos

    # Espera hasta que se carguen los elementos tipo "article" (anuncios)
    WebDriverWait(driver, 20).until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "article"))
    )
    time.sleep(2)  # Espera extra para carga completa

    anuncios = driver.find_elements(By.CSS_SELECTOR, "article")
    urls = []
    for anuncio in anuncios[:cantidad]:  # Toma solo la cantidad deseada
        try:
            link = anuncio.find_element(By.TAG_NAME, "a").get_attribute("href")  # Extrae el link del anuncio
            if link:
                urls.append(link)
        except:
            continue

    driver.quit()  # Cierra el navegador
    return urls  # Retorna lista de URLs

def scrape_detalle_anuncio(url):
    # Configura Chrome headless para scrapear cada anuncio
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.get(url)  # Abre la página del anuncio

    try:
        # Espera que cargue el título para asegurar contenido visible
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
    except:
        print(f"Timeout cargando título en {url}")

    # Extrae título, precio y ubicación con manejo de errores
    try:
        titulo = driver.find_element(By.TAG_NAME, "h1").text
    except:
        titulo = None

    try:
        precio = driver.find_element(By.CSS_SELECTOR, "div.prices-and-fees__price[data-test='listing-price']").text
    except:
        precio = None

    ubicacion = None
    try:
        ubicacion = driver.find_element(By.CSS_SELECTOR, "[data-qa='POSTING_DETAIL_LOCATION']").text
    except:
        try:
            ubicacion = driver.find_element(By.CSS_SELECTOR, ".location").text
        except:
            try:
                ubicacion = driver.find_element(By.XPATH, "//div[contains(text(),'Posadas')]").text
            except:
                ubicacion = None

    driver.quit()  # Cierra el navegador

    # Devuelve diccionario con datos extraídos
    return {
        "titulo": titulo,
        "precio": precio,
        "ubicacion": ubicacion,
        "url": url
    }

def insertar_propiedades_supabase(supabase, propiedades):
    # Inserta la lista de propiedades en la tabla "propiedades" de Supabase
    if not propiedades:
        print("No hay propiedades para insertar.")
        return

    response = supabase.table("propiedades").insert(propiedades).execute()

    # Manejo básico de errores en la respuesta
    if hasattr(response, "error") and response.error:
        print("Error al insertar datos:", response.error)
    elif "error" in response and response["error"]:
        print("Error al insertar datos:", response["error"])
    else:
        print(f"Datos insertados correctamente: {len(propiedades)} registros.")

def main():
    # Obtiene URL y KEY de Supabase desde variables de entorno
    url_supabase = os.getenv("SUPABASE_URL")
    key_supabase = os.getenv("SUPABASE_KEY")

    if not url_supabase or not key_supabase:
        print("ERROR: Variables SUPABASE_URL y SUPABASE_KEY deben estar configuradas.")
        return

    supabase = create_client(url_supabase, key_supabase)  # Conecta con Supabase

    url_busqueda = "https://www.properati.com.ar/s/posadas/terreno/venta"
    print("Obteniendo URLs de anuncios...")
    urls = obtener_urls_anuncios(url_busqueda)  # Obtiene URLs de anuncios

    print(f"URLs obtenidas: {len(urls)}")

    propiedades = []
    for i, u in enumerate(urls, start=1):
        print(f"Scrapeando {i}/{len(urls)}: {u}...")
        info = scrape_detalle_anuncio(u)
        propiedades.append(info)
        time.sleep(2)  # Pausa para evitar bloqueos

    print("Insertando datos en Supabase...")
    insertar_propiedades_supabase(supabase, propiedades)  # Inserta datos en la base

if __name__ == "__main__":
    main()
