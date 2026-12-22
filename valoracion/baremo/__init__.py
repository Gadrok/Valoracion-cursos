# -*- coding: utf-8 -*-
"""Baremo configurable de la fase de concurso.

El baremo es un dato del proceso (no está en el código): se guarda dentro del proyecto y también
como archivo aparte (.baremo) para reutilizarlo. Este paquete no depende de la interfaz.

* modelo: estructura del baremo (apartados, reglas, criterios y citas de las bases) y archivo .baremo.
* calculo: puntuación con decimales exactos y desglose de cada punto hasta su regla y su base.
* comprobaciones: avisos al configurar (sin corregir nada).
* plantillas: baremos de partida (solo formación, Biblioteca, Inserción) y conversión desde la 2.1.0.
"""
