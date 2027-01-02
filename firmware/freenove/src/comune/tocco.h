#pragma once
bool toccoAccendi();                                // dopo Wire.begin(38, 39)
bool toccoLeggi(int &x, int &y);                    // vero finche' il dito e' giu'; alzato solo dopo 60 ms di silenzio
