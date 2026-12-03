"use strict";

if (typeof tailwind !== "undefined") {
    tailwind.config = {
        darkMode: "media",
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
                        '"Iskoola Pota"',
                        '"Noto Sans Sinhala"',
                        "sans-serif",
                    ],
                },
            },
        },
    };
}
