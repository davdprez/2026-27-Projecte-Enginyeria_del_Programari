# SeniorLife MVP – Contractes i patrons de disseny

## Arquitectura MVC
L'aplicació se separa en tres capes. El **Model** (`model/`) conté les entitats, els contractes, la Factory, el Singleton i els repositoris. El **Controlador** (`controller/`) implementa la lògica dels casos d'ús (registre d'usuaris, CU03 *Unir-se a un grup social* i alerta SOS). La **Vista** és una aplicació web en català (`web.py` + `static/index.html`): un servidor creat amb `http.server` que exposa una petita API JSON i serveix una única pàgina HTML adaptada a pantalles grans, botons grans i alt contrast, seguint els wireframes. També es manté una vista alternativa per consola (`main.py`). Cap de les dues vistes conté regles de negoci: totes les decisions les prenen els controladors.

## Contractes (interfícies amb `abc.ABC`)
Els contractes defineixen *què* s'ha de poder fer, no *com*. Els controladors depenen només d'aquestes abstraccions (principi d'inversió de dependències), de manera que es pot canviar l'emmagatzematge sense tocar la lògica.
- **IUserRepository**: desar usuaris, cercar-los per id o correu i obtenir els familiars d'una persona gran.
- **ISocialGroupRepository**: desar i cercar grups, inscriure membres, comprovar la inscripció i comptar places ocupades.
- **IAlertRepository**: desar alertes SOS i consultar-les per persona gran.
- **IAlertObserver**: un únic mètode `notify(alert, senior)` que han d'implementar tots els qui vulguin rebre avisos SOS.

## Patrons de disseny
1. **Factory Method (`UserFactory`)**: crea el tipus d'usuari correcte (`Senior`, `Relative`, `Doctor`, `Finance`) a partir del rol i valida els rols invàlids. Afegir un rol nou només requereix una línia a la taula de rols.
2. **Singleton (`DatabaseConnection`)**: garanteix una única connexió a SQLite a tota l'aplicació. Accepta `":memory:"` per als tests i té `reset_instance()` perquè cada test comenci amb una base de dades neta.
3. **Repository**: aïlla l'accés a dades darrere dels contractes. Hi ha una implementació *InMemory* (diccionaris i llistes), usada als tests unitaris perquè són ràpids i no depenen de cap BD, i una implementació *SQLite* (persistència real), usada per l'aplicació i pels tests d'integració.
4. **Observer (`AlertController` + `IAlertObserver`)**: quan una persona gran activa l'SOS, el controlador (subjecte) desa l'alerta i notifica automàticament tots els observadors subscrits. `FamilyNotifier` n'és un observador concret que avisa els familiars vinculats. Es poden afegir nous observadors (p. ex. el metge) sense modificar `AlertController`.

## Estratègia de proves (`unittest`)
- **Tests unitaris** (`tests/test_unit.py`): proven la lògica de forma aïllada amb repositoris *InMemory* (Factory, cerca buida, duplicats, grup sense places, notificació a l'Observer).
- **Tests d'integració** (`tests/test_integration.py`): proven els fluxos complets contra SQLite: registre → grups → cerca → inscripció → persistència a la BD, i el flux complet de l'alerta SOS amb notificació.
