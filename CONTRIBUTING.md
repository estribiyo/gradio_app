# Guía de Contribución para Gradio App

¡Hola\! Estamos encantados de que quieras contribuir a la Gradio App. Tu ayuda es valiosa para mejorar esta interfaz de usuario para Private GPT.

Esta guía te ayudará a entender cómo puedes aportar y qué pasos seguir.

-----

## ¿Cómo Contribuir?

Hay muchas formas de contribuir a este proyecto:

  * **Informar de Errores (Bugs)**: Si encuentras un error, por favor, infórmanos.
  * **Sugerir Mejoras (Features)**: Comparte tus ideas para nuevas funcionalidades o mejoras.
  * **Escribir Código**: Envía tus propias contribuciones de código.
  * **Mejorar la Documentación**: Ayuda a que este `README.md` y otras guías sean más claras y completas.

-----

## Reportar Errores

Si encuentras un error, por favor, ábrete un *issue* en el repositorio de GitHub. Para que podamos ayudarte lo más rápido posible, incluye la siguiente información:

  * **Pasos para Reproducir**: Describe cómo podemos replicar el error.
  * **Comportamiento Esperado**: Qué esperabas que ocurriera.
  * **Comportamiento Actual**: Qué ocurrió realmente.
  * **Capturas de Pantalla o Registros (Logs)**: Si es posible, adjunta imágenes o fragmentos de los logs de Docker que muestren el error.
  * **Tu Entorno**: Versión de Docker, sistema operativo, versión de Python, etc.

-----

## Sugerir Mejoras

Si tienes una idea para una nueva funcionalidad o una mejora en las existentes, también puedes abrir un *issue* en GitHub. Por favor, describe tu idea con la mayor claridad posible:

  * **¿Cuál es la funcionalidad/mejora?**
  * **¿Qué problema resuelve?** o **¿Qué beneficio aporta?**
  * **¿Cómo te imaginas que funcionaría?** (si tienes ideas específicas)

-----

## Contribuir con Código

Nos encanta recibir contribuciones de código. Para ello, sigue este proceso:

1.  **Haz un "Fork" del Repositorio**: Crea una copia del repositorio en tu cuenta de GitHub.
2.  **Clona tu "Fork" Localmente**:
    ```bash
    git clone https://github.com/tu-usuario/gradio-app.git
    cd gradio-app
    ```
3.  **Crea una Nueva Rama (Branch)**:
    Usa un nombre descriptivo para tu rama (por ejemplo, `feature/nueva-pestaña-csv` o `fix/error-carga-pdf`).
    ```bash
    git checkout -b nombre-de-tu-rama
    ```
4.  **Realiza tus Cambios**:
      * Escribe tu código, asegurándote de seguir el estilo y las convenciones del proyecto.
      * Asegúrate de que tus cambios no introduzcan nuevos errores. Si es posible, añade tests.
      * **Importante**: Si tus cambios requieren nuevas dependencias de Python, añádelas a `requirements.txt`. Si son dependencias del sistema operativo o extras de `unstructured`, ten en cuenta cómo se instalan en el `Dockerfile` (recuerda que estamos usando un Dockerfile multi-etapa).
5.  **Prueba tus Cambios**:
    Asegúrate de que la aplicación sigue funcionando correctamente con tus modificaciones. Si es un *bug fix*, verifica que el bug ya no se reproduce.
6.  **Haz un "Commit" de tus Cambios**:
    Escribe mensajes de commit claros y concisos.
    ```bash
    git add .
    git commit -m "feat: Añade nueva funcionalidad X"
    # o "fix: Corrige error al cargar PDF"
    ```
7.  **Sube tus Cambios a tu "Fork"**:
    ```bash
    git push origin nombre-de-tu-rama
    ```
8.  **Abre un "Pull Request" (PR)**:
    Ve a la página de tu repositorio en GitHub y abre un Pull Request hacia la rama `main` del repositorio original.
      * Asegúrate de que la descripción del PR sea clara y explique los cambios, el problema que resuelve y cómo probarlo.
      * Haz referencia a los *issues* relevantes si los hay (por ejemplo, `Closes #123`).

-----

## Estilo de Código

Por favor, sigue el estilo de código existente en el proyecto. Intentamos mantener un código limpio y legible.

-----

## Preguntas

Si tienes alguna pregunta o necesitas ayuda, no dudes en abrir un *issue* o contactar con los mantenedores del proyecto.

¡Gracias por tu interés en contribuir\!
