# Guía didáutica (Bable/Asturianu) — perf-reporter

Esta guía esplica pasu a pasu cómo usar `perf-reporter` pa unviar informes de rindimientu del sistema per corréu (Gmail/Hotmail) en Linux, macOS, FreeBSD y Windows.

## 1. ¿Qué fai'l programa?

1. Recueye métriques del sistema (tiempu encendíu, carga, CPU, memoria, discos, procesos).
2. Xenera un informe en testu.
3. Únvialu per corréu pente medies de SMTP.
4. (Opcional) Prográmase automáticamente cola frecuencia que escueyas.

## 2. Requisitos

- Python 3.8 o superior.
- Accesu a un sirvidor SMTP (Gmail, Outlook/Hotmail, etc.).
- Pa la interfaz gráfica: Tkinter.
  - Debian/Ubuntu: `sudo apt install python3-tk`
  - Fedora: `sudo dnf install python3-tkinter`
  - macOS/Windows: de vezu yá vien incluyíu.

## 3. Primer usu (mou fácil)

### 3.1 Ver un informe ensin unviar corréu

```bash
python3 src/perf_reporter.py --report-only
```

Esto permite confirmar que'l programa pue lleer les métriques del to sistema.

### 3.2 Abrir la interfaz gráfica

```bash
python3 src/perf_reporter.py --gui
```

Na ventana vas poder:
- Poner los datos SMTP.
- Indicar destinatarios (separaos por comes).
- Escoyer frecuencia y hora.
- Guardar la configuración.
- Unviar una prueba.
- Instalar/quitar la programación.

## 4. Configurar Gmail

Gmail de vezu nun permite la contraseña normal p'aplicaciones esternes. Tienes qu'usar una **contraseña d'aplicación**:

1. Activa la verificación en 2 pasos na to cuenta de Google.
2. Crea una "Contraseña d'aplicación".
3. Usa estos datos:

- Host SMTP: `smtp.gmail.com`
- Puertu: `587`
- TLS: activáu
- Usuariu: `la_to_cuenta@gmail.com`
- Contraseña: la contraseña d'aplicación

Exemplu pela consola:

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.gmail.com \
  --set smtp_port 587 \
  --set smtp_user la_to_cuenta@gmail.com \
  --set smtp_password "LA_TO_CONTRASENA_D_APLICACION" \
  --set from_addr la_to_cuenta@gmail.com \
  --set to_addrs "la_to_cuenta@gmail.com,otra_persona@hotmail.com" \
  --set use_tls true
```

## 5. Configurar Hotmail / Outlook

Datos habituales:

- Host SMTP: `smtp.office365.com`
- Puertu: `587`
- TLS: activáu
- Usuariu: el to corréu completu
- Contraseña: la to contraseña (o contraseña d'aplicación si la cuenta lo pide)

```bash
python3 src/perf_reporter.py \
  --set smtp_host smtp.office365.com \
  --set smtp_port 587 \
  --set smtp_user la_to_cuenta@hotmail.com \
  --set smtp_password "LA_TO_CONTRASENA" \
  --set from_addr la_to_cuenta@hotmail.com \
  --set to_addrs "destín@gmail.com" \
  --set use_tls true
```

## 6. Unviar una prueba

```bash
python3 src/perf_reporter.py --send-test
```

Si funciona, vas ver un mensaxe de confirmación. Si falla, revisa:
- La contraseña d'aplicación.
- El puertu (587 con TLS, 465 con SSL).
- Que'l proveedor permita SMTP.

## 7. Programar unvios automáticos

### 7.1 Exemplu: tolos díes a les 08:30

```bash
python3 src/perf_reporter.py --set schedule.enabled true --set schedule.frequency daily --set schedule.time 08:30
python3 src/perf_reporter.py --install-schedule
```

### 7.2 Exemplu: cada 15 minutos

```bash
python3 src/perf_reporter.py --set schedule.frequency every_n_minutes --set schedule.every_n_minutes 15
python3 src/perf_reporter.py --install-schedule
```

### 7.3 Exemplu: selmanal (llunes 07:00)

```bash
python3 src/perf_reporter.py --set schedule.frequency weekly --set schedule.weekday mon --set schedule.time 07:00
python3 src/perf_reporter.py --install-schedule
```

### 7.4 Quitar la programación

```bash
python3 src/perf_reporter.py --remove-schedule
```

## 8. ¿Ónde se guarda la configuración?

- Ficheru: `~/.config/perf-reporter/config.json`
- Rexistru: `~/.config/perf-reporter/perf-reporter.log`

La contraseña guárdase nesi ficheru llocal (con permisos restrinxíos en Linux/macOS/FreeBSD). Nun la compartas nin la xubas a Git.

## 9. Usu en Windows

En PowerShell:

```powershell
python .\src\perf_reporter.py --gui
python .\src\perf_reporter.py --run
```

Pa instalar la xera programada, executa `--install-schedule` (usa'l Programador de xeres de Windows).

## 10. Usu en macOS y FreeBSD

- macOS: la programación instálase con `launchd` (LaunchAgent del usuariu).
- FreeBSD: la programación instálase con `crontab` (asegúrate de que `cron` tea activu).

## 11. Solución de problemes

- **Error d'autenticación SMTP**: usa contraseña d'aplicación (Gmail) o revisa la seguridá de la cuenta.
- **Nun s'instala la programación**: comprueba que esista `crontab` (Linux/FreeBSD) o los permisos del Programador de xeres (Windows).
- **Nun abre la GUI**: instala Tkinter.
- **Nun llega'l corréu**: revisa'l corréu puxarra (spam) y el rexistru `perf-reporter.log`.
