"""contract.json (what QML asks of the window's program, taken from the Python one) -> contract.h: a base class for each object. A property gives what stands in
`v`; a slot that has no code yet says so once in the log. The real classes (backend.h ...) take over one member after the other.
    python native/window/contract.py CONTRACT.json OUT.h"""
import json
import sys

NAMES = {"backend": "BackendBase", "tools": "ToolsBase", "backend.phone": "PhoneBase", "backend.keyPicker": "KeyPickerBase"}


def arg(t):
    return t if t in ("int", "bool", "double", "qlonglong") else "const %s&" % t


def split(sig):
    name, rest = sig[:-1].split("(", 1)
    return name, [x for x in rest.split(",") if x]


def main(src, out):
    r = json.load(open(src, encoding="utf-8"))
    o = ["// Made by contract.py. Do not edit.", "#pragma once", "#include <QObject>", "#include <QVariant>", "#include <QHash>", "#include <QSet>", "",
         "struct Missing { static void say(const char* what); };      // a member without code yet: once in the log", ""]
    for key, cls in NAMES.items():
        c = r[key]
        o.append("class %s : public QObject {\n    Q_OBJECT" % cls)
        names = {p[0] for p in c["props"]}
        for n, t, sig, _, const in c["props"]:
            o.append("    Q_PROPERTY(%s %s READ %s_%s)" % (t, n, n, " NOTIFY " + sig if sig else " CONSTANT"))
        o.append("public:\n    using QObject::QObject; QHash<QString, QVariant> v;")
        for n, t, *_ in c["props"]:
            get = "v.value(QStringLiteral(\"%s\"))" % n
            o.append("    virtual %s %s_() const { return %s; }" % (t, n, get if t == "QVariant" else "%s.value<%s>()" % (get, t)))
        o.append("Q_SIGNALS:")
        for sig, _, pn in c["signals"]:
            n, a = split(sig)
            if n.startswith("_"):
                continue
            o.append("    void %s(%s);" % (n, ", ".join(arg(t) + " " + (p or "a%d" % i) for i, (t, p) in enumerate(zip(a, pn + [""] * len(a))))))
        o.append("public Q_SLOTS:")
        seen = set()
        for sig, ret, _ in c["slots"]:
            n, a = split(sig)
            if n in names or sig in seen or n.startswith("_"):
                continue
            seen.add(sig)
            ret = ret or "void"
            o.append("    virtual %s %s(%s) { Missing::say(\"%s.%s\");%s }" % (ret, n, ", ".join(arg(t) for t in a), key, n, "" if ret == "void" else " return {};"))
        o.append("};\n")
    open(out, "w", encoding="utf-8", newline="\n").write("\n".join(o))


if __name__ == "__main__":
    main(*sys.argv[1:3])
