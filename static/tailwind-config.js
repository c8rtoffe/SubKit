"use strict";

if (typeof tailwind !== "undefined") {
    tailwind.config = {
        darkMode: "class",
        theme: {
            extend: {
                fontFamily: {
                    sans: [
                        '"Plus Jakarta Sans"',
                        '"Inter"',
                        "-apple-system",
                        "BlinkMacSystemFont",
                        '"Segoe UI Variable"',
                        '"Segoe UI"',
                        '"Sinhala Sangam MN"',
                        '"Iskoola Pota"',
                        '"Noto Sans Sinhala"',
                        "sans-serif",
                    ],
                },
            },
        },
    };
}
