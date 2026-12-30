# Guía didáctica (Español) — perf-reporter

Esta guía explica paso a paso cómo usar `perf-reporter` para enviar informes de rendimiento del sistema por correo (Gmail/Hotmail) en Linux, macOS, FreeBSD y Windows.

## 1. ¿Qué hace el programa?

1. Recoge métricas del sistema (tiempo encendido, carga, CPU, memoria, discos, procesos).
2. Genera un informe de texto.
3. Lo envía por correo mediante SMTP.
4. (Opcional) Se programa automáticamente con la frecuencia que elijas.

## 2. Requisitos

- Python 3.8 o superior.
- Acceso a un servidor SMTP (Gmail, Outlook/Hotmail, etc.).
- Para la interfaz gráfica: Tkinter.
  - Debian/Ubuntu: `sudo apt install python3-tk`
  - Fedora: `sudo dnf install python3-tkinter`
  - macOS/Windows: normalmente ya viene incluido.

## 3. Primer uso (modo fácil)

### 3.1 Ver un informe sin enviar correo

```bash
python3 src/perf_reporter.py --report-only
```

Esto te permite confirmar que el programa puede leer las métricas de tu sistema.

### 3.2 Abrir la interfaz gráfica

```bash
python3 src/perf_reporter.py --gui
```

En la ventana podrás:
- Poner los datos SMTP.
- Indicar destinatarios (separados por comas).
- Elegir frecuencia y hora.
- Guardar configuración.
- Enviar una prueba.
- Instalar/quitar la programación.

## 4. Configurar Gmail

Gmail no suele permitir la contraseña normal para aplicaciones externas. Debes usar una **contraseña de aplicación**:

1. Activa la verificación en 2 pasos en tu cuenta Google.
2. Crea una "Contraseña de aplicación".
3. Usa estos datos:

- Host SMTP: `smtp.gmail.com`
- Puerto: `587`
- TLS: activado
- Usuario: `tu_cuenta@gmail.com`
- Contraseña: la contraseña de aplicación (16 caracteres)

Ejemplo por consola:

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.gmail.com \
  --set smtp_port 587 \
  --set smtp_user tu_cuenta@gmail.com \
  --set smtp_password "TU_CONTRASENA_DE_APLICACION" \
  --set from_addr tu_cuenta@gmail.com \
  --set to_addrs "tu_cuenta@gmail.com,otra_persona@hotmail.com" \
  --set use_tls true
```

## 5. Configurar Hotmail / Outlook

Datos habituales:

- Host SMTP: `smtp.office365.com`
- Puerto: `587`
- TLS: activado
- Usuario: tu correo completo
- Contraseña: tu contraseña (o contraseña de aplicación si tu cuenta lo exige)

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.office365.com \
  --set smtp_port 587 \
  --set smtp_user tu_cuenta@hotmail.com \
  --set smtp_password "TU_CONTRASENA" \
  --set from_addr tu_cuenta@hotmail.com \
  --set to_addrs "destino@gmail.com" \
  --set use_tls true
```

## 6. Enviar una prueba

```bash
python3 src/perf_reporter.py --send-test
```

Si funciona, verás un mensaje de confirmación. Si falla, revisa:
- Contraseña de aplicación.
- Puerto (587 con TLS, 465 con SSL).
- Que el proveedor permita SMTP.

## 7. Programar envíos automáticos

### 7.1 Ejemplo: todos los días a las 08:30

```bash
python3 src/perf_reporter.py --set schedule.enabled true --set schedule.frequency daily --set schedule.time 08:30
python3 src/perf_reporter.py --install-schedule
```

### 7.2 Ejemplo: cada 15 minutos

```bash
python3 src/perf_reporter.py --set schedule.frequency every_n_minutes --set schedule.every_n_minutes 15
python3 src/perf_reporter.py --install-schedule
```

### 7.3 Ejemplo: semanal (lunes 07:00)

```bash
python3 src/perf_reporter.py --set schedule.frequency weekly --set schedule.weekday mon --set schedule.time 07:00
python3 src/perf_reporter.py --install-schedule
```

### 7.4 Quitar la programación

```bash
python3 src/perf_reporter.py --remove-schedule
```

## 8. ¿Dónde se guarda la configuración?

- Archivo: `~/.config/perf-reporter/config.json`
- Registro: `~/.config/perf-reporter/perf-reporter.log`

La contraseña se guarda en ese archivo local (con permisos restringidos en Linux/macOS/FreeBSD). No lo compartas ni lo subas a Git.

## 9. Uso en Windows

En PowerShell:

```powershell
python .\src\perf_reporter.py --gui
python .\src\perf_reporter.py --run
```

Para instalar la tarea programada, ejecuta `--install-schedule` (usa el Programador de tareas de Windows).

## 10. Uso en macOS y FreeBSD

- macOS: la programación se instala con `launchd` (LaunchAgent del usuario).
- FreeBSD: la programación se instala con `crontab` (asegúrate de que `cron` esté activo).

## 11. Solución de problemas

- **Error de autenticación SMTP**: usa contraseña de aplicación (Gmail) o revisa seguridad de la cuenta.
- **No se instala la programación**: verifica que exista `crontab` (Linux/FreeBSD) o permisos del Programador de tareas (Windows).
- **No abre la GUI**: instala Tkinter.
- **No llega el correo**: revisa spam y el registro `perf-reporter.log`.
