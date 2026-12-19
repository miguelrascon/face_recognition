import cv2
import face_recognition
import pickle
import numpy as np
import pyttsx3
import threading
import pythoncom
import queue
import time
import pygame
import os
import json

# --- 1. CONFIGURAR VOZ (HELENA) ---
engine_temp = pyttsx3.init()
voices = engine_temp.getProperty('voices')
id_voz_espanol = next((v.id for v in voices if "helena" in v.name.lower() or "spanish" in v.name.lower()), voices[0].id)
del engine_temp

cola_voz = queue.Queue()

# --- 2. CONFIGURAR MÚSICA (PYGAME) ---
pygame.mixer.init()

# Cargar efectos de sonido (Asegúrate de tener la carpeta 'sfx' creada)
try:
    sfx_scan = pygame.mixer.Sound("sfx/beep.mp3")
    sfx_scan.set_volume(0.2) # Volumen bajo para el escaneo constante
    
    print("Sonidos SFX cargados correctamente.")
except Exception as e:
    print(f"Advertencia: No se pudieron cargar los efectos de sonido. {e}")
    # Creamos objetos vacíos para que no de error si faltan archivos
    class DummySound:
        def play(self): pass
        def stop(self): pass
    sfx_scan = DummySound()


def reproducir_musica(archivo):
    """ Función para cargar y sonar el audio de fondo """
    if archivo and os.path.exists(archivo):
        try:
            pygame.mixer.music.load(archivo)
            pygame.mixer.music.set_volume(0.8) # Volumen normal
            pygame.mixer.music.play()
        except Exception as e:
            print(f"Error al cargar música: {e}")

def worker_voz():
    """ Hilo de voz: baja música, habla y sube música. Reinicia el motor cada vez. """
    while True:
        texto = cola_voz.get()
        if texto is None: break 
        
        try:
            pythoncom.CoInitialize()
            
            # 1. Bajamos volumen de la música para que se oiga a Helena
            pygame.mixer.music.set_volume(0.1)
            
            engine = pyttsx3.init()
            engine.setProperty('voice', id_voz_espanol)
            engine.setProperty('rate', 145)
            
            print(f">>> Helena hablando: {texto}")
            engine.say(texto)
            engine.runAndWait()
            
            # 2. Limpieza y subida de volumen
            engine.stop()
            del engine
            time.sleep(0.3)
            pygame.mixer.music.set_volume(0.8)
            
        except Exception as e:
            print(f"Error en el motor de voz: {e}")
            pygame.mixer.music.set_volume(0.8)
        finally:
            cola_voz.task_done()

# Iniciamos el hilo de gestión de audio
threading.Thread(target=worker_voz, daemon=True).start()

# --- 3. CARGAR DATOS DESDE JSON ---
ARCHIVO_JSON = "personas.json"

def cargar_diccionario():
    if not os.path.exists(ARCHIVO_JSON):
        print(f"¡ERROR! No encuentro el archivo {ARCHIVO_JSON}")
        return {}
    
    try:
        with open(ARCHIVO_JSON, 'r', encoding='utf-8') as f:
            datos = json.load(f)
            print(f"Diccionario cargado: {len(datos)} personas en la base de datos.")
            return datos
    except Exception as e:
        print(f"Error al leer el JSON: {e}")
        return {}

# Cargamos los datos en la variable
datos_personas = cargar_diccionario()

# --- FUNCIÓN AUXILIAR PARA DIBUJAR ESQUINAS SCI-FI ---
def dibujar_esquinas(img, pt1, pt2, color, grosor=2, longitud=20):
    x1, y1 = pt1
    x2, y2 = pt2
    # Esquina superior izquierda
    cv2.line(img, (x1, y1), (x1 + longitud, y1), color, grosor)
    cv2.line(img, (x1, y1), (x1, y1 + longitud), color, grosor)
    # Esquina superior derecha
    cv2.line(img, (x2, y1), (x2 - longitud, y1), color, grosor)
    cv2.line(img, (x2, y1), (x2, y1 + longitud), color, grosor)
    # Esquina inferior izquierda
    cv2.line(img, (x1, y2), (x1 + longitud, y2), color, grosor)
    cv2.line(img, (x1, y2), (x1, y2 - longitud), color, grosor)
    # Esquina inferior derecha
    cv2.line(img, (x2, y2), (x2 - longitud, y2), color, grosor)
    cv2.line(img, (x2, y2), (x2, y2 - longitud), color, grosor)

# --- 4. CARGA DE DATOS ---
with open("caras_codificadas.dat", "rb") as f:
    datos = pickle.load(f)
    known_face_encodings = datos["codificaciones"]
    known_face_names = datos["nombres"]

detector_rapido = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
video_capture = cv2.VideoCapture(0)

# --- 5. PARÁMETROS DE ESTABILIDAD ---
conteo_fotogramas = 0
FOTOGRAMAS_A_SALTAR = 5 
LIMITE_AUSENCIA = 40       # Margen de olvido (aprox 6-8 seg)
TOLERANCIA = 0.60        # Precisión
CONTEO_CONFIRMACION = 4  # Estabilidad de detección

face_locations = []
face_names = []
ultimo_nombre_saludado = None
contador_ausencia = 0
persona_actual_conteo = 0
nombre_en_espera = None

print("--- SISTEMA COMPLETO: VOZ + MÚSICA ESTABLE ---")

while True:
    ret, frame = video_capture.read()
    if not ret: break
    frame = cv2.flip(frame, 1) 
    conteo_fotogramas += 1

    if conteo_fotogramas % FOTOGRAMAS_A_SALTAR == 0:
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        rects_opencv = detector_rapido.detectMultiScale(gray_frame, 1.1, 5)

        nuevas_locations = []
        for (x, y, w, h) in rects_opencv:
            nuevas_locations.append((y, x + w, y + h, x))
        face_locations = nuevas_locations

        if face_locations:
            contador_ausencia = 0
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

            face_names = []
            for face_encoding in face_encodings:
                face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
                best_match_index = np.argmin(face_distances)

                name = "Desconocido"
                if face_distances[best_match_index] < TOLERANCIA:
                    name = known_face_names[best_match_index]
                
                face_names.append(name)

                # --- FILTRO DE CONFIRMACIÓN ---
                if name == nombre_en_espera:
                    persona_actual_conteo += 1
                    if persona_actual_conteo < CONTEO_CONFIRMACION:
                        sfx_scan.play()
                else:
                    nombre_en_espera = name
                    persona_actual_conteo = 0

                if persona_actual_conteo >= CONTEO_CONFIRMACION:
                    sfx_scan.stop()
                    if name != ultimo_nombre_saludado:
                        # 1. Disparamos la música primero
                        if name in datos_personas and "cancion" in datos_personas[name]:
                            reproducir_musica(datos_personas[name]["cancion"])
                        
                        # 2. Preparamos la frase
                        if name in datos_personas:
                            frase = datos_personas[name]["frase"]
                        elif name == "Desconocido":
                            frase = "INTRUSO!! No eres de la familia"
                        else:
                            frase = f"Hola {name}"
                        
                        # 3. Mandamos a la cola de voz
                        cola_voz.put(frase)
                        ultimo_nombre_saludado = name
        else:
            face_names = []
            contador_ausencia += 1
            if contador_ausencia > LIMITE_AUSENCIA:
                if ultimo_nombre_saludado is not None:
                    print("DEBUG: Reseteando por ausencia.")
                    ultimo_nombre_saludado = None
                    nombre_en_espera = None
                    pygame.mixer.music.fadeout(2000)

# --- DIBUJAR CON EFECTOS SCI-FI ---
    for (top, right, bottom, left), name in zip(face_locations, face_names):
        
        # --- LÓGICA DE COLORES ---
        if name == "Desconocido":
            color_estado = (0, 0, 255) # Rojo
        elif name == ultimo_nombre_saludado:
             color_estado = (0, 255, 0) # Verde fijo (ya saludado)
        else:
             color_estado = (0, 255, 255) # Amarillo (analizando)

        # --- SELECCIÓN DEL TIPO DE DIBUJO ---
        
        # MODO 1: ESCANEO ACTIVO (Si te conoce pero aún no te ha saludado)
        if name != "Desconocido" and ultimo_nombre_saludado != name:
            # 1. Dibujar esquinas futuristas en lugar del cuadro aburrido
            dibujar_esquinas(frame, (left, top), (right, bottom), color_estado, grosor=3, longitud=25)
            
            # 2. Línea de escáner que baja
            alto_cara = bottom - top
            progreso_ratio = min(persona_actual_conteo / CONTEO_CONFIRMACION, 1.0)
            posicion_scanner = top + int(alto_cara * progreso_ratio)
            # Dibujamos una línea horizontal que baja según el progreso
            cv2.line(frame, (left, posicion_scanner), (right, posicion_scanner), color_estado, 2)
            
            # 3. Barra de progreso (La que ya tenías, integrada aquí)
            bar_x1, bar_y1 = left, bottom + 15
            bar_x2, bar_y2 = right, bottom + 25
            cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x2, bar_y2), (50, 50, 50), -1) # Fondo gris
            
            ancho_total = bar_x2 - bar_x1
            ancho_progreso = int(progreso_ratio * ancho_total)
            
            # Cambio de color al completar
            color_barra = (0, 255, 0) if progreso_ratio >= 1.0 else (0, 255, 255)
            texto_barra = "ACCESO CONCEDIDO" if progreso_ratio >= 1.0 else f"ESCANDEANDO... {int(progreso_ratio*100)}%"

            if ancho_progreso > 0:
                cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x1 + ancho_progreso, bar_y2), color_barra, -1)
            
            cv2.putText(frame, texto_barra, (left, bar_y2 + 20), cv2.FONT_HERSHEY_PLAIN, 1.0, color_barra, 1)
            cv2.putText(frame, name.upper(), (left, top - 10), cv2.FONT_HERSHEY_PLAIN, 1.5, color_estado, 2)

        # MODO 2: ESTADO FINAL (Desconocido o ya saludado)
        else:
            # Dibujo estándar más simple
            cv2.rectangle(frame, (left, top), (right, bottom), color_estado, 2)
            # Un fondo oscurito para el nombre para que se lea mejor
            cv2.rectangle(frame, (left, top - 30), (right, top), color_estado, cv2.FILLED)
            cv2.putText(frame, name, (left + 5, top - 5), cv2.FONT_HERSHEY_DUPLEX, 0.8, (0,0,0), 1)

    # --- UI: MOSTRAR VARIABLES EN PANTALLA ---
    texto_info = f"Umbral confirmacion: {CONTEO_CONFIRMACION}"
    
    # Dibujar un fondo negro detrás del texto para que se lea bien siempre
    cv2.rectangle(frame, (5, 5), (350, 35), (0, 0, 0), -1) 
    
    # Dibujar el texto (en color blanco o cian)
    cv2.putText(frame, texto_info, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)


    cv2.imshow('Navidad IA: Helena + Musica', frame)
    tecla = cv2.waitKey(1) & 0xFF
    if tecla == ord('q'): break
    if tecla == ord('m'):
        pygame.mixer.music.stop()
    if tecla == ord('6'):
        CONTEO_CONFIRMACION += 1
        print(f"CONTEO_CONFIRMACIÓN SUBIDO A: {CONTEO_CONFIRMACION}")
    if tecla == ord('5'):
        if CONTEO_CONFIRMACION >1:
            CONTEO_CONFIRMACION -= 1    
            print(f"CONTEO_CONFIRMACIÓN BAJADO A: {CONTEO_CONFIRMACION}")

pygame.mixer.music.stop()
video_capture.release()
cv2.destroyAllWindows()