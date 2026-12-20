"""Faux module XPPython3.xp pour tester le plugin hors de X-Plane.

Il imite seulement les fonctions utilisees par AeroCarriere. Il ne garantit
pas que l'API reelle est identique, mais il detecte les erreurs de plomberie
(fautes de frappe, mauvais enchainements, exceptions)."""
import sys
import types


class FakeXP(types.ModuleType):
    WidgetClass_MainWindow = 1
    WidgetClass_Button = 3
    WidgetClass_Caption = 6
    Property_MainWindowHasCloseBoxes = 1200
    Property_ButtonType = 1300
    Property_ButtonBehavior = 1301
    PushButton = 0
    ButtonBehaviorPushButton = 0
    Message_CloseButtonPushed = 1200
    Msg_PushButtonPressed = 1300
    CommandBegin = 0
    MSG_PLANE_LOADED = 102
    MSG_AIRPORT_LOADED = 103

    def __init__(self, root):
        types.ModuleType.__init__(self, "XPPython3.xp")
        self.root = root
        self.data = {}
        self.widgets = {}
        self.callbacks = {}
        self.flight_loops = []
        self.spoken = []
        self.commands = {}
        self.menus = []
        self._next = 100

    def _id(self):
        self._next += 1
        return self._next

    # chemins
    def getSystemPath(self):
        return self.root

    # datarefs
    def findDataRef(self, name):
        return name

    def getDataf(self, ref):
        return float(self.data.get(ref, 0.0))

    getDatad = getDataf

    def getDatai(self, ref):
        return int(self.data.get(ref, 0))

    def setDataf(self, ref, value):
        self.data[ref] = float(value)

    def getDatavi(self, ref, values, offset, count):
        arr = list(self.data.get(ref, [0] * count))
        values.extend(arr[offset:offset + count])
        return len(values)

    def getDatab(self, ref, values, offset, count):
        raw = self.data.get(ref, b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = bytearray(raw)[offset:offset + count]
        values.extend(raw)
        return len(raw)

    def getNthAircraftModel(self, index):
        return ("Cessna_172SP.acf", "/xp/Aircraft/Cessna_172SP.acf")

    # widgets
    def getScreenSize(self):
        return (1920, 1080)

    def createWidget(self, l, t, r, b, visible, descriptor, is_root, container, cls):
        assert t > b and r > l, "geometrie invalide"
        wid = self._id()
        self.widgets[wid] = {"geom": (l, t, r, b), "visible": bool(visible),
                             "text": descriptor, "parent": container, "cls": cls,
                             "props": {}}
        return wid

    def setWidgetProperty(self, wid, prop, value):
        self.widgets[wid]["props"][prop] = value

    def addWidgetCallback(self, wid, cb):
        self.callbacks[wid] = cb

    def setWidgetDescriptor(self, wid, text):
        assert isinstance(text, str)
        self.widgets[wid]["text"] = text

    def showWidget(self, wid):
        self.widgets[wid]["visible"] = True

    def hideWidget(self, wid):
        self.widgets[wid]["visible"] = False

    def isWidgetVisible(self, wid):
        return 1 if self.widgets[wid]["visible"] else 0

    def bringRootWidgetToFront(self, wid):
        pass

    def destroyWidget(self, wid, children):
        self.widgets.pop(wid, None)

    def click(self, wid):
        """Simule un clic : le message remonte jusqu'a la fenetre principale."""
        w = wid
        while w:
            cb = self.callbacks.get(w)
            if cb and cb(self.Msg_PushButtonPressed, w, wid, 0):
                return True
            w = self.widgets[w]["parent"]
        return False

    def visible_texts(self):
        return [w["text"] for w in self.widgets.values() if w["visible"]]

    # menus et commandes
    def findPluginsMenu(self):
        return "plugins"

    def appendMenuItem(self, menu, name, ref):
        self.menus.append((menu, name, ref))
        return len(self.menus) - 1

    def createMenu(self, name, parent, item, handler, ref):
        self.menu_handler = handler
        return "menu-aerocarriere"

    def destroyMenu(self, menu):
        pass

    def removeMenuItem(self, menu, idx):
        pass

    def createCommand(self, name, desc):
        return name

    def registerCommandHandler(self, cmd, handler, before, ref):
        self.commands[cmd] = handler

    def unregisterCommandHandler(self, cmd, handler, before, ref):
        self.commands.pop(cmd, None)

    def registerFlightLoopCallback(self, cb, interval, ref):
        self.flight_loops.append(cb)

    def unregisterFlightLoopCallback(self, cb, ref):
        self.flight_loops.remove(cb)

    def speakString(self, text):
        self.spoken.append(text)


def install(root):
    fake = FakeXP(root)
    pkg = types.ModuleType("XPPython3")
    pkg.xp = fake
    sys.modules["XPPython3"] = pkg
    sys.modules["XPPython3.xp"] = fake
    return fake
