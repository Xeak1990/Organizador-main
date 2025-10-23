import os
import shutil
import threading
from tkinter import messagebox
from core.clasificador import (
    clasificar_texto,
    clasificar_imagen,
    categorias_texto_simple,
    categorias_imagen_simple
)

def organizar_archivos(ruta, progreso, salida, ventana, stop_event): 
    if not os.path.exists(ruta): # Verificar si la ruta existe
        messagebox.showerror("Error", "La carpeta no existe.")
        return # Salir si la ruta no existe

    archivos = [f for f in os.listdir(ruta) if os.path.isfile(os.path.join(ruta, f))] # Listar solo archivos
    total = len(archivos) # Contar archivos
    if total == 0: # Verificar si hay archivos
        messagebox.showinfo("Info", "No hay archivos para organizar.") 
        return # Salir si no hay archivos

    # Crear solo carpetas necesarias
    todas_categorias = list(set(categorias_texto_simple + categorias_imagen_simple)) # Unir y eliminar duplicados
    for cat in todas_categorias: # Crear carpetas si no existen
        os.makedirs(os.path.join(ruta, cat), exist_ok=True) # Crear carpeta si no existe

    salida.delete("1.0", "end") # Limpiar salida
    salida.insert("end", f"🚀 Archivos encontrados: {total}\n\n") 
    ventana.update() # Actualizar ventana

    exitosos = 0 # Contador de éxitos
    errores = 0 # Contador de errores

    for i, archivo in enumerate(archivos, 1): # Enumerar archivos
        if stop_event.is_set(): # Verificar si se debe detener
            salida.insert("end", "\n⏹ Proceso detenido por el usuario.\n")
            salida.see("end")
            break # Salir si se debe detener
 
        try: # Manejar cada archivo
            ruta_archivo = os.path.join(ruta, archivo) # Ruta completa del archivo
            ext = os.path.splitext(archivo)[1].lower() # Extensión del archivo

            # Clasificación
            if ext in [".txt", ".pdf", ".docx"]: # Archivos de texto
                categoria = clasificar_texto(ruta_archivo) # Clasificar texto
                tipo = "🤖" 
            elif ext in [".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"]: # Archivos de imagen
                categoria = clasificar_imagen(ruta_archivo) # Clasificar imagen
                tipo = "🖼️"
            else:
                categoria = "otro"
                tipo = "📦"

            salida.insert("end", f"📄 [{i}/{total}] {archivo} → {categoria}\n") 
            ventana.update() # Actualizar ventana

            # Mover archivo
            destino = os.path.join(ruta, categoria, archivo) # Ruta de destino
            if os.path.dirname(ruta_archivo) != os.path.dirname(destino): # Evitar mover a la misma carpeta
                shutil.move(ruta_archivo, destino) # Mover archivo
                exitosos += 1 # Incrementar éxitos

            # Actualizar barra de progreso (0 a 1 para CTk)
            progreso.set(i / total) # Actualizar progreso
            ventana.update_idletasks() # Actualizar tareas pendientes

        except Exception as e: # Manejar errores
            errores += 1 # Incrementar errores
            salida.insert("end", f"   ❌ Error: {str(e)[:100]}...\n") # Mostrar error
            continue # Continuar con el siguiente archivo

    if not stop_event.is_set(): # Si no se detuvo
        salida.insert("end", f"\n🎉 Proceso completado\nArchivos organizados: {exitosos}\nErrores: {errores}\n") 
        messagebox.showinfo("Finalizado", f"Archivos organizados: {exitosos}\nErrores: {errores}")
