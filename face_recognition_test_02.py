import face_recognition
import os
import pickle
from PIL import Image  # <-- IMPORTANTE: Importamos la biblioteca de imágenes
import numpy           # <-- IMPORTANTE: Importamos numpy

CARPETA_CARAS = "fotos"

print("Iniciando escaneo de caras conocidas (Versión con 'fix' de RGB)...")

codificaciones_conocidas = []
nombres_conocidos = []


for nombre_persona in os.listdir(CARPETA_CARAS):
    carpeta_persona = os.path.join(CARPETA_CARAS, nombre_persona)
    
    # Nos aseguramos de que sea una carpeta
    if not os.path.isdir(carpeta_persona):
        continue
        
    print(f"Aprendiendo caras de: {nombre_persona}")

    # Recorremos cada foto DENTRO de la carpeta de la persona
    for nombre_archivo in os.listdir(carpeta_persona):
        ruta_imagen = os.path.join(carpeta_persona, nombre_archivo)
        
        # --- INICIO DEL CÓDIGO CORREGIDO ---
# --- INICIO DEL CÓDIGO (VERSIÓN FINAL A PRUEBA DE BALAS) ---
        try:
            # Try primary loader first: face_recognition.load_image_file
            try:
                imagen = face_recognition.load_image_file(ruta_imagen)
                print(f"    * Loaded via face_recognition.load_image_file: shape={imagen.shape}, dtype={imagen.dtype}")
            except Exception as inner_e:
                # Fallback: use PIL directly (convert to RGB then numpy)
                print(f"    * load_image_file failed ({type(inner_e).__name__}), falling back to PIL for '{nombre_archivo}'")
                img_pil = Image.open(ruta_imagen)
                try:
                    print(f"    * PIL: format={img_pil.format}, mode={img_pil.mode}, size={img_pil.size}")
                except Exception:
                    print(f"    * PIL: unable to read format/mode for '{ruta_imagen}'")
                img_rgb = img_pil.convert('RGB')
                imagen = numpy.array(img_rgb)

            # Ensure type is uint8
            if imagen.dtype != numpy.uint8:
                imagen = imagen.astype(numpy.uint8)

            # If image has alpha channel (4 channels), drop alpha
            if imagen.ndim == 3 and imagen.shape[2] == 4:
                imagen = imagen[:, :, :3]

            # Make contiguous
            imagen = numpy.ascontiguousarray(imagen)

            print(f"  > Foto '{nombre_archivo}' preparada. shape={imagen.shape}, dtype={imagen.dtype}, contiguous={imagen.flags['C_CONTIGUOUS']}")

            # Extra diagnostics to help understand dlib rejection
            try:
                print(f"    * DEBUG ndim={imagen.ndim}, shape={imagen.shape}, strides={imagen.strides}, flags={imagen.flags}")
            except Exception:
                pass

            # 6. (Paso clave) Obtenemos la LISTA de codificaciones
            # Try the normal call, but provide fallbacks with more normalization
            lista_codificaciones = []
            try:
                lista_codificaciones = face_recognition.face_encodings(imagen)
            except RuntimeError as e:
                print(f"    * face_encodings raised RuntimeError: {e}")
                # First fallback: force a writable, contiguous copy of uint8
                try:
                    imagen2 = numpy.ascontiguousarray(imagen.copy(), dtype=numpy.uint8)
                    print(f"    * Fallback1: trying with copy: shape={imagen2.shape}, dtype={imagen2.dtype}, contiguous={imagen2.flags['C_CONTIGUOUS']}")
                    lista_codificaciones = face_recognition.face_encodings(imagen2)
                except Exception as e2:
                    print(f"    * Fallback1 failed: {type(e2).__name__}: {e2}")
                    # Second fallback: save to a temp JPEG and reload via face_recognition.load_image_file
                    try:
                        from PIL import Image as PILImage
                        tmp_name = f"._tmp_fix_{nombre_archivo}"
                        # Ensure extension
                        if not tmp_name.lower().endswith('.jpg'):
                            tmp_name = tmp_name + '.jpg'
                        PILImage.fromarray(imagen.astype(numpy.uint8)).save(tmp_name, format='JPEG')
                        print(f"    * Fallback2: saved temporary JPEG '{tmp_name}', reloading and retrying")
                        imagen3 = face_recognition.load_image_file(tmp_name)
                        lista_codificaciones = face_recognition.face_encodings(imagen3)
                        try:
                            os.remove(tmp_name)
                        except Exception:
                            pass
                    except Exception as e3:
                        print(f"    * Fallback2 failed: {type(e3).__name__}: {e3}")
                        # Third fallback: rebuild the image explicitly via PIL.frombytes
                        try:
                            from PIL import Image as PILImage
                            h, w = imagen.shape[0], imagen.shape[1]
                            # Ensure we have 3 channels
                            if imagen.ndim == 3 and imagen.shape[2] == 3:
                                raw = imagen.tobytes()
                                rebuilt = PILImage.frombytes('RGB', (w, h), raw)
                                imagen4 = numpy.array(rebuilt)
                                imagen4 = numpy.ascontiguousarray(imagen4, dtype=numpy.uint8)
                                print(f"    * Fallback3: rebuilt via frombytes: shape={imagen4.shape}, dtype={imagen4.dtype}, contiguous={imagen4.flags['C_CONTIGUOUS']}")
                                lista_codificaciones = face_recognition.face_encodings(imagen4)
                            else:
                                print("    * Fallback3 skipped: image is not 3-channel RGB")
                                lista_codificaciones = []
                        except Exception as e4:
                            print(f"    * Fallback3 failed: {type(e4).__name__}: {e4}")
                            lista_codificaciones = []
            except Exception as e:
                # Any other exception from face_recognition
                print(f"    * face_encodings unexpected exception: {type(e).__name__}: {e}")
                lista_codificaciones = []
            
            # 7. (Paso clave) Comprobamos si se encontró una cara
            if len(lista_codificaciones) > 0:
                # 8. Si sí, cogemos la primera
                codificacion = lista_codificaciones[0]
                
                # 9. Guardamos
                codificaciones_conocidas.append(codificacion)
                nombres_conocidos.append(nombre_persona)
                print(f"  > ¡ÉXITO! Foto '{nombre_archivo}' aprendida.")
            else:
                # Esto es un "IndexError" manejado limpiamente
                print(f"ADVERTENCIA: Se procesó '{nombre_archivo}', pero no se encontró ninguna cara.")

        except Exception as e:
            # Capturamos todos los errores, incluido el tuyo
            # Imprimimos también el tipo de excepción para diagnóstico
            print(f"ERROR FATAL al procesar '{nombre_archivo}'. Tipo: {type(e).__name__}. Detalle: {e}")
        # --- FIN DEL CÓDIGO ---

print("\n¡Proceso completado!")
print(f"Total de codificaciones aprendidas: {len(codificaciones_conocidas)}")

# Guardamos los datos para no tener que repetir esto
print("Guardando datos de caras en 'caras_codificadas.dat'...")
datos_caras = {"codificaciones": codificaciones_conocidas, "nombres": nombres_conocidos}

with open("caras_codificadas.dat", "wb") as f:
    pickle.dump(datos_caras, f)

print("¡Datos guardados! Listo para la Fase 4.")
print("Número de personas aprendidas:", len(set(nombres_conocidos)))
print("Nombres de personas aprendidas:", set(nombres_conocidos))
