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
    print("Error: No se encontró la API_KEY en el archivo .env")
    exit()

genai.configure(api_key=API_KEY)
# Utilizo el modelo-2.5-flash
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
        #Leemos el archivo .xml
        tree = ET.parse(archivo_entrada) 
        #Lee la etiqueta que envuelve a todas las demas del .xml
        root = tree.getroot()
        # Busca exactamente la etiqueta que querramos
        nuevo_root = ET.Element("InventarioOIDs")
        
        # Extraer OIDs únicos
        # Busca todas las etiquetas "item" en el texto, sacando el texto de dentro y quitandole los espacios sobrantes, solo lo hace si la etiqueta no esta vacia
        oids_originales = [el.text.strip() for el in root.findall('.//item') if el.text]
        # Eliminamos duplicados
        oids_unicos = list(dict.fromkeys(oids_originales))
        
        print(f"🚀 Iniciando proceso de {len(oids_unicos)} OIDs...")

        for oid in oids_unicos:
            exito = False
            intentos_oid = 0
            
            # Mientras nO haya tenido éxito Y lleve menos de 3 intentos... se sigue probando
            while not exito and intentos_oid < 3:
                try:
                    print(f"📡 Consultando: {oid}...", end=" ", flush=True)
                    
                    # El prompt que mando a la IA
                    prompt = (
                        f"Analiza el OID SNMP: {oid}. "
                        "Responde exclusivamente un objeto JSON con estas claves: "
                        "oid, empresa, dispositivo, descripcion, desglose."
                    )
                    
                    #Respuesta de la IA
                    response = model.generate_content(prompt)
                    # Traduccion de la respuesta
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
                    # Esperamos 8 segundos entre cada consulta
                    time.sleep(8) 

                except Exception as e:
                    # codigo 429 significa exceso de peticiones
                    if "429" in str(e):
                        print(f"\n Cuota llena. Esperando 30 segundos...")
                        time.sleep(30)
                        intentos_oid += 1
                    else:
                        #En caso de que el OID no exista o surja cualquier error le decimos al bucle que siga con el siguiente y este lo deje.
                        print(f"\n Error en {oid}: {e}")
                        exito = True # Saltamos para no entrar en bucle infinito

        # Guardar archivo final
        nuevo_tree = ET.ElementTree(nuevo_root)
        # ident pone los espacios y saltos de línea bonitos para que el XML se pueda leer por humanos y no sea una línea gigante.
        ET.indent(nuevo_tree, space="  ")
        #Guardamos el archivo en el dsico duro
        nuevo_tree.write(archivo_salida, encoding="utf-8", xml_declaration=True)
        print(f"\n✨ PROCESO FINALIZADO. Revisa: {archivo_salida}")

    except Exception as e:
        print(f"💥 Error crítico: {e}")

if __name__ == "__main__":
    root_tk = tk.Tk(); root_tk.withdraw()
    ruta = filedialog.askopenfilename()
    if ruta:
        enriquecer_xml(ruta, "oids_enriquecidos.xml")