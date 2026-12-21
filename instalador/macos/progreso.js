// Ventana de progreso nativa (Cocoa) del instalador, en JavaScript for Automation (osascript).
// Lee el archivo de estado que escribe instalar.sh:
//   "porcentaje|mensaje"
//   "BLOQUEO|mensaje"
//   "FIN|mensaje|rutaApp|rutaDmg|rutaLog"
//   "ERROR|mensaje|rutaLog"
//   "CANCELADO|mensaje"
// El botón Cancelar crea <estado>.cancelar, que instalar.sh vigila.
ObjC.import('Cocoa');

function ejecutar(programa, argumentos) {
    try {
        var arr = $.NSMutableArray.alloc.init;
        for (var i = 0; i < argumentos.length; i++) {
            arr.addObject($(String(argumentos[i])));
        }
        $.NSTask.launchedTaskWithLaunchPathArguments($(programa), arr);
    } catch (e) { }
}

function etiqueta(texto, tam, negrita, secundaria, multilinea) {
    var tf = multilinea ? $.NSTextField.wrappingLabelWithString($(texto))
                        : $.NSTextField.labelWithString($(texto));
    tf.setFont(negrita ? $.NSFont.boldSystemFontOfSize(tam) : $.NSFont.systemFontOfSize(tam));
    if (secundaria) { tf.setTextColor($.NSColor.secondaryLabelColor); }
    tf.setSelectable(false);
    return tf;
}

function run(argv) {
    var rutaEstado = argv[0];
    var rutaIcono = argv[1] || '';
    var titulo = argv[2] || 'Instalar Valoración Cursos';
    var version = argv[3] || '';
    var modo = argv[4] || 'codigo';
    var cancelado = false;
    var estadoFinal = '';
    var rutaApp = '', rutaDmg = '', rutaLog = '';
    var cerrarYa = false;

    var app = $.NSApplication.sharedApplication;
    app.setActivationPolicy(0);  // NSApplicationActivationPolicyRegular: ventana normal en el Dock
    app.finishLaunching;
    if (rutaIcono) {
        var icono = $.NSImage.alloc.initWithContentsOfFile($(rutaIcono));
        if (!icono.isNil()) { app.setApplicationIconImage(icono); }
    }

    var W = 560, H = 236;
    var win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer(
        $.NSMakeRect(0, 0, W, H), 1 | 4, 2, false);  // título + minimizable
    win.setTitle($(titulo));
    win.setReleasedWhenClosed(false);

    var cabTexto = 'Instalando Valoración Cursos' + (version ? ' ' + version : '');
    var cab = etiqueta(cabTexto, 15, true, false, false);
    cab.setFrame($.NSMakeRect(24, H - 46, W - 48, 22));

    var msg = etiqueta('Preparando la instalación…', 13, false, false, true);
    msg.setFrame($.NSMakeRect(24, H - 104, W - 48, 48));

    var barra = $.NSProgressIndicator.alloc.initWithFrame($.NSMakeRect(24, H - 134, W - 48, 20));
    barra.setIndeterminate(false);
    barra.setMinValue(0);
    barra.setMaxValue(100);
    barra.setDoubleValue(1);

    var notaModo = (modo === 'paquete')
        ? 'Instalación rápida sin Internet. Tus ajustes y datos se conservan.'
        : 'La primera instalación tarda unos minutos. Puedes seguir usando el Mac.';
    var pie = etiqueta(notaModo, 11, false, true, true);
    pie.setFrame($.NSMakeRect(24, 52, W - 48, 32));

    var credito = etiqueta(
        'Fernando Jesús Hernández Ruiz · Técnico de Administración General · Ayuntamiento de Benalmádena',
        10.5, false, true, false);
    credito.setFrame($.NSMakeRect(24, 20, W - 260, 20));

    ObjC.registerSubclass({
        name: 'VCControlador',
        methods: {
            'cancelar:': {
                types: ['void', ['id']],
                implementation: function (sender) {
                    cancelado = true;
                    $.NSString.stringWithString($('1')).writeToFileAtomicallyEncodingError(
                        $(rutaEstado + '.cancelar'), true, 4, null);
                    sender.setEnabled(false);
                    sender.setTitle($('Cancelando…'));
                }
            },
            'abrirApp:': {
                types: ['void', ['id']],
                implementation: function () {
                    if (rutaApp) { ejecutar('/usr/bin/open', [rutaApp]); }
                    cerrarYa = true;
                }
            },
            'mostrarDmg:': {
                types: ['void', ['id']],
                implementation: function () {
                    if (rutaDmg) { ejecutar('/usr/bin/open', ['-R', rutaDmg]); }
                }
            },
            'verRegistro:': {
                types: ['void', ['id']],
                implementation: function () {
                    if (rutaLog) { ejecutar('/usr/bin/open', ['-e', rutaLog]); }
                }
            },
            'cerrar:': {
                types: ['void', ['id']],
                implementation: function () {
                    cerrarYa = true;
                }
            }
        }
    });
    var ctrl = $.VCControlador.alloc.init;

    function boton(texto, x, w, accion, principal) {
        var b = $.NSButton.alloc.initWithFrame($.NSMakeRect(x, 14, w, 32));
        b.setTitle($(texto));
        b.setBezelStyle(1);  // NSBezelStyleRounded
        b.setTarget(ctrl);
        b.setAction(accion);
        if (principal) { b.setKeyEquivalent($('\r')); }
        return b;
    }

    var btnCancelar = boton('Cancelar', W - 134, 110, 'cancelar:', false);
    var btnPrimario = boton('Abrir Valoración Cursos', W - 208, 184, 'abrirApp:', true);
    var btnSecundario = boton('Mostrar .dmg', W - 336, 120, 'mostrarDmg:', false);
    var btnCerrar = boton('Cerrar', W - 430, 86, 'cerrar:', false);
    btnPrimario.setHidden(true);
    btnSecundario.setHidden(true);
    btnCerrar.setHidden(true);

    var vista = win.contentView;
    vista.addSubview(cab);
    vista.addSubview(msg);
    vista.addSubview(barra);
    vista.addSubview(pie);
    vista.addSubview(credito);
    vista.addSubview(btnCancelar);
    vista.addSubview(btnPrimario);
    vista.addSubview(btnSecundario);
    vista.addSubview(btnCerrar);

    win.center;
    win.makeKeyAndOrderFront(null);
    app.activateIgnoringOtherApps(true);

    function traerAlFrente() {
        win.makeKeyAndOrderFront(null);
        app.activateIgnoringOtherApps(true);
    }

    var ultimo = '', autoCierreEn = null;
    while (!cerrarYa) {
        var limite = $.NSDate.dateWithTimeIntervalSinceNow(0.2);
        while (true) {
            var ev = app.nextEventMatchingMaskUntilDateInModeDequeue(
                4294967295, limite, $('kCFRunLoopDefaultMode'), true);
            if (ev.isNil()) { break; }
            app.sendEvent(ev);
        }
        if (autoCierreEn !== null) {
            if ($.NSDate.date.timeIntervalSince1970 >= autoCierreEn) {
                if (estadoFinal === 'FIN' && rutaApp) { ejecutar('/usr/bin/open', [rutaApp]); }
                break;
            }
            continue;
        }
        var txt = $.NSString.stringWithContentsOfFileEncodingError($(rutaEstado), 4, null);
        if (txt.isNil()) { continue; }
        var linea = ObjC.unwrap(txt).trim();
        if (linea === ultimo || linea === '') { continue; }
        ultimo = linea;

        var partes = linea.split('|');
        var clave = partes[0];
        var texto = partes[1] || '';

        if (clave === 'FIN') {
            estadoFinal = 'FIN';
            rutaApp = partes[2] || '';
            rutaDmg = partes[3] || '';
            rutaLog = partes[4] || '';
            barra.setDoubleValue(100);
            cab.setStringValue($('Instalación completada'));
            msg.setStringValue($(texto || 'Valoración Cursos está lista en Aplicaciones.'));
            pie.setStringValue($(rutaDmg
                ? 'También se ha creado un .dmg junto al instalador para reinstalar o pasar a otro Mac.'
                : 'Ya puedes abrir la aplicación desde Aplicaciones o Launchpad.'));
            btnCancelar.setHidden(true);
            credito.setHidden(true);
            btnPrimario.setHidden(false);
            btnCerrar.setHidden(false);
            if (rutaDmg) {
                btnCerrar.setFrame($.NSMakeRect(W - 430, 14, 86, 32));
                btnSecundario.setHidden(false);
            } else {
                btnCerrar.setFrame($.NSMakeRect(W - 304, 14, 88, 32));
            }
            traerAlFrente();
            autoCierreEn = $.NSDate.date.timeIntervalSince1970 + 120;
        } else if (clave === 'ERROR') {
            estadoFinal = 'ERROR';
            rutaLog = partes[2] || '';
            cab.setStringValue($('No se ha podido instalar Valoración Cursos'));
            msg.setTextColor($.NSColor.systemRedColor);
            msg.setStringValue($(texto + '\nLa versión que tuvieras instalada sigue funcionando.'));
            pie.setStringValue($(rutaLog ? 'Registro: ' + rutaLog : ''));
            btnCancelar.setHidden(true);
            credito.setHidden(true);
            btnPrimario.setTitle($('Cerrar'));
            btnPrimario.setAction('cerrar:');
            btnPrimario.setFrame($.NSMakeRect(W - 134, 14, 110, 32));
            btnPrimario.setHidden(false);
            if (rutaLog) {
                btnSecundario.setTitle($('Ver registro'));
                btnSecundario.setAction('verRegistro:');
                btnSecundario.setFrame($.NSMakeRect(W - 266, 14, 124, 32));
                btnSecundario.setHidden(false);
            }
            traerAlFrente();
            autoCierreEn = $.NSDate.date.timeIntervalSince1970 + 300;
        } else if (clave === 'CANCELADO') {
            estadoFinal = 'CANCELADO';
            cab.setStringValue($('Instalación cancelada'));
            msg.setStringValue($(texto || 'No se ha cambiado nada en tu Mac.'));
            pie.setStringValue($(''));
            btnCancelar.setHidden(true);
            credito.setHidden(true);
            btnPrimario.setTitle($('Cerrar'));
            btnPrimario.setAction('cerrar:');
            btnPrimario.setFrame($.NSMakeRect(W - 134, 14, 110, 32));
            btnPrimario.setHidden(false);
            traerAlFrente();
            autoCierreEn = $.NSDate.date.timeIntervalSince1970 + 60;
        } else if (clave === 'BLOQUEO') {
            btnCancelar.setEnabled(false);
            msg.setStringValue($(texto));
        } else {
            var v = parseFloat(clave);
            if (!isNaN(v)) { barra.setDoubleValue(v); }
            msg.setStringValue($(texto));
        }
        win.displayIfNeeded;
    }
    win.orderOut(null);
    return cancelado ? 'cancelado' : 'ok';
}
