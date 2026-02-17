import os
import json
import time
import xml.etree.ElementTree as ET
import tkinter as tk
from tkinter import filedialog
from dotenv import load_dotenv
import google.generativeai as genai

# 1. CONFIGURACIÓN
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    print("❌ Error: No se encontró la API_KEY en el archivo .env")
    exit()

genai.configure(api_key=API_KEY)
# FORZAMOS EL MODELO 1.5 FLASH (El 2.0 te está dando el error de límite 0)
model = genai.GenerativeModel('gemini-2.5-flash')

def limpiar_json(texto):
    texto = texto.strip()
    if "```json" in texto:
        texto = texto.split("```json")[1].split("```")[0]
    elif "```" in texto:
        texto = texto.split("```")[1].split("```")[0]
    return texto.strip()

def enriquecer_xml(archivo_entrada, archivo_salida):
    try:
        
        tree = ET.parse(archivo_entrada) 
        root = tree.getroot()
        nuevo_root = ET.Element("InventarioOIDs")
        
        # Extraer OIDs únicos
        oids_originales = [el.text.strip() for el in root.findall('.//item') if el.text]
        oids_unicos = list(dict.fromkeys(oids_originales))
        
        print(f"🚀 Iniciando proceso de {len(oids_unicos)} OIDs...")

        for oid in oids_unicos:
            exito = False
            intentos_oid = 0
            
            while not exito and intentos_oid < 3:
                try:
                    print(f"📡 Consultando: {oid}...", end=" ", flush=True)
                    
                    prompt = (
                        f"Analiza el OID SNMP: {oid}. "
                        "Responde exclusivamente un objeto JSON con estas claves: "
                        "oid, empresa, dispositivo, descripcion, desglose."
                    )
                    
                    response = model.generate_content(prompt)
                    # El SDK a veces devuelve una lista, tomamos el primero
                    datos = json.loads(limpiar_json(response.text))
                    
                    # Si la respuesta es una lista (por el formato de lotes anterior)
                    if isinstance(datos, list): datos = datos[0]

                    # Crear nodo en el XML
                    item_info = ET.SubElement(nuevo_root, "item_info")
                    ET.SubElement(item_info, "oid").text = str(oid)
                    ET.SubElement(item_info, "empresa").text = str(datos.get("empresa", "N/A"))
                    ET.SubElement(item_info, "dispositivo").text = str(datos.get("dispositivo", "N/A"))
                    ET.SubElement(item_info, "descripcion").text = str(datos.get("descripcion", "N/A"))
                    ET.SubElement(item_info, "desglose").text = str(datos.get("desglose", "N/A"))

                    print("✅")
                    exito = True
                    # PAUSA CRÍTICA: Esperamos 8 segundos entre cada consulta
                    time.sleep(8) 

                except Exception as e:
                    if "429" in str(e):
                        print(f"\n⏳ Cuota llena. Esperando 30 segundos...")
                        time.sleep(30)
                        intentos_oid += 1
                    else:
                        print(f"\n⚠️ Error en {oid}: {e}")
                        exito = True # Saltamos para no entrar en bucle infinito

        # Guardar archivo final
        nuevo_tree = ET.ElementTree(nuevo_root)
        ET.indent(nuevo_tree, space="  ")
        nuevo_tree.write(archivo_salida, encoding="utf-8", xml_declaration=True)
        print(f"\n✨ PROCESO FINALIZADO. Revisa: {archivo_salida}")

    except Exception as e:
        print(f"💥 Error crítico: {e}")

if __name__ == "__main__":
    root_tk = tk.Tk(); root_tk.withdraw()
    ruta = filedialog.askopenfilename()
    if ruta:
        enriquecer_xml(ruta, "oids_enriquecidos.xml")