// Ventana de progreso nativa (Cocoa) del instalador, en JavaScript for Automation (osascript).
// Lee el archivo de estado que escribe instalar.sh: una línea "porcentaje|mensaje" o "FIN|…"/"ERROR|…".
// El botón Cancelar crea el archivo <estado>.cancelar, que instalar.sh vigila.
ObjC.import('Cocoa');

function run(argv) {
    var rutaEstado = argv[0];
    var rutaIcono = argv[1] || '';
    var titulo = argv[2] || 'Instalar Valoración Cursos';
    var cancelado = false;

    var app = $.NSApplication.sharedApplication;
    app.setActivationPolicy(0);            // NSApplicationActivationPolicyRegular: ventana normal con icono en el Dock
    app.finishLaunching;
    if (rutaIcono) {
        var icono = $.NSImage.alloc.initWithContentsOfFile($(rutaIcono));
        if (!icono.isNil()) { app.setApplicationIconImage(icono); }
    }

    // Botón Cancelar: objeto destino registrado en el puente ObjC
    ObjC.registerSubclass({
        name: 'VCCancelador',
        methods: {
            'cancelar:': {
                types: ['void', ['id']],
                implementation: function (sender) {
                    cancelado = true;
                    $.NSString.stringWithString($('1')).writeToFileAtomicallyEncodingError(
                        $(rutaEstado + '.cancelar'), true, 4, null);   // 4 = NSUTF8StringEncoding
                    sender.setEnabled(false);
                    sender.setTitle($('Cancelando…'));
                }
            }
        }
    });
    var destino = $.VCCancelador.alloc.init;

    var W = 540, H = 190;
    // Estilo: con título (1) y minimizable (4); sin botón de cerrar para no interrumpir a medias
    var win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer($.NSMakeRect(0, 0, W, H), 1 | 4, 2, false);
    win.setTitle($(titulo));
    win.setReleasedWhenClosed(false);

    var cab = $.NSTextField.labelWithString($('Instalando Valoración Cursos 2.0'));
    cab.setFont($.NSFont.boldSystemFontOfSize(15));
    cab.setFrame($.NSMakeRect(24, H - 50, W - 48, 22));

    var msg = $.NSTextField.labelWithString($('Preparando la instalación…'));
    msg.setFont($.NSFont.systemFontOfSize(13));
    msg.setFrame($.NSMakeRect(24, H - 82, W - 48, 20));

    var barra = $.NSProgressIndicator.alloc.initWithFrame($.NSMakeRect(24, H - 116, W - 48, 20));
    barra.setIndeterminate(false);
    barra.setMinValue(0);
    barra.setMaxValue(100);
    barra.setDoubleValue(1);

    var pie = $.NSTextField.labelWithString($('La primera instalación tarda unos minutos. Puedes seguir usando el Mac.'));
    pie.setFont($.NSFont.systemFontOfSize(11));
    pie.setTextColor($.NSColor.secondaryLabelColor);
    pie.setFrame($.NSMakeRect(24, 22, W - 160, 34));

    var boton = $.NSButton.alloc.initWithFrame($.NSMakeRect(W - 128, 18, 104, 32));
    boton.setTitle($('Cancelar'));
    boton.setBezelStyle(1);                // NSBezelStyleRounded
    boton.setTarget(destino);
    boton.setAction('cancelar:');

    var vista = win.contentView;
    vista.addSubview(cab); vista.addSubview(msg); vista.addSubview(barra);
    vista.addSubview(pie); vista.addSubview(boton);
    win.center;
    win.makeKeyAndOrderFront(null);
    app.activateIgnoringOtherApps(true);

    var ultimo = '', finEn = null;
    while (true) {
        // Atender eventos de la ventana durante 0,2 s (clics, redibujado)
        var limite = $.NSDate.dateWithTimeIntervalSinceNow(0.2);
        while (true) {
            var ev = app.nextEventMatchingMaskUntilDateInModeDequeue(4294967295, limite, $('kCFRunLoopDefaultMode'), true);
            if (ev.isNil()) { break; }
            app.sendEvent(ev);
        }
        if (finEn !== null) {
            if ($.NSDate.date.timeIntervalSince1970 >= finEn) { break; }
            continue;
        }
        var txt = $.NSString.stringWithContentsOfFileEncodingError($(rutaEstado), 4, null);
        if (txt.isNil()) { continue; }
        var linea = ObjC.unwrap(txt).trim();
        if (linea === ultimo || linea === '') { continue; }
        ultimo = linea;
        var p = linea.indexOf('|');
        var clave = p >= 0 ? linea.substring(0, p) : linea;
        var texto = p >= 0 ? linea.substring(p + 1) : '';
        if (clave === 'FIN') {
            barra.setDoubleValue(100);
            msg.setStringValue($(texto || 'Instalación completada.'));
            boton.setEnabled(false);
            finEn = $.NSDate.date.timeIntervalSince1970 + 2.5;
        } else if (clave === 'ERROR' || clave === 'SALIR') {
            break;                          // instalar.sh muestra el mensaje de error
        } else if (clave === 'BLOQUEO') {   // fase final: ya no se puede cancelar sin dejarlo a medias
            boton.setEnabled(false);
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
