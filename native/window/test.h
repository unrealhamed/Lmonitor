// The frame of every test_*.cpp: each line [what, input] is answered with one line of JSON (same.py asks).
#pragma once
#include <QCoreApplication>
#include "base.h"
template <class F> int answer(int c, char** v, F f) {
    QCoreApplication app(c, v); QFile in, out; (void)in.open(stdin, QIODevice::ReadOnly); (void)out.open(stdout, QIODevice::WriteOnly);
    while (!in.atEnd()) { QByteArray l = in.readLine().trimmed(); if (l.isEmpty()) continue; V q = V::parse(l); out.write(f(q[0].s(), q[1]).json().replace("NaN", "null") + "\n"); out.flush(); } return 0;
}
