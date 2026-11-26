\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{tudelft-beamer}[2026/10/12 v26.2 TU Delft beamer class]

\DeclareKeys[tudelft-beamer] {
  fourier.if = @fourier,
}

% all other options are passed on to beamer
\DeclareUnknownKeyHandler[tudelft-beamer]
  {\PassOptionsToClass{\CurrentOption}{beamer}}

\PassOptionsToClass{\CurrentOption}{beamer}

\ProcessKeyOptions[tudelft-beamer]

\LoadClass{beamer}

\usepackage[absolute,overlay]{textpos}
\setlength{\TPHorizModule}{\paperwidth}
\setlength{\TPVertModule}{\paperheight}
\usepackage{tikz}
\usetikzlibrary{shapes.geometric}

\usepackage{mathtools}
\usepackage{siunitx}
\usepackage{qrcode}

\usepackage{hyperref}


\RequirePackage{tudelft-fonts}
\if@fourier
  \newcommand{\titlefont}{\scshape}
\else
  \newcommand{\titlefont}{\robotoslab}
\fi
\usepackage{tudelft-colors}
\usepackage{tudelft-frame}
\usepackage{tudelft-logo}

% BIB SETTINGS
\usepackage[
  backend=biber,
  giveninits=true,
  maxnames=30,
  maxcitenames=20,
  uniquename=init,
  url=false,
  style=authoryear,
]{biblatex}
\setlength\bibitemsep{3mm} % space between entries in the reference list
\renewcommand{\bibfont}{\normalfont\scriptsize}
\renewcommand{\cite}[1]{\footnote<.->[frame]{\fullcite{#1}}}

\setbeamercolor{background canvas}{bg=tud Blue,fg=white}

\if@fourier
  \usefonttheme{serif}
  \let\robotoslab\bfseries
\fi

\setbeamerfont{structure}{series=\robotoslab}
\setbeamercolor{structure}{fg=tud Blue}
\setbeamertemplate{navigation symbols}{}

\newcommand{\grid}{%
  \begin{abstikz}[font=\tiny, opacity=0.5]
    \pgfkeys{/pgf/number format/.cd,fixed,fixed zerofill,precision=2}
    \foreach \x in {0.005,0.01,...,1} {
      \draw[gray, very thin] (\x, 0) -- ++(0, 1);}
    \foreach \y in {0.01,0.02,...,1} {
      \draw[gray, very thin] (0, \y) -- ++(1, 0);}
    \foreach \x in {0.00001,0.05002,...,1} {
      \draw[thick] (\x, 0) -- ++(0, 1);
      \node[anchor=south east, rotate=90] at (\x\paperwidth+0.2ex, \paperheight+0.5ex) {\pgfmathprintnumber{\x}};}
    \foreach \y in {0.00001,0.05002,...,1} {
      \draw[thick] (0, \y) -- ++(1, 0);
      \node[anchor=south east] at (\paperwidth-0ex, \y\paperheight-0.2ex) {\pgfmathprintnumber{\y}};
      \node[anchor=south west] at (0ex, \y\paperheight-0.2ex)
       {\pgfmathparse{1-\y}\pgfmathprintnumber{\pgfmathresult}};}
  \end{abstikz}}
