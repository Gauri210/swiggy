/** Swiggy brand palette: orange primary (#FC8019), near-black text,
 * warm off-white background. See src/index.css for the full token set. */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        swiggy: {
          orange: "#FC8019",
          "orange-dark": "#E66A00",
          "orange-soft": "#FFF1E3",
          dark: "#1C1C1C",
        },
        good: "#1BA672",
        warn: "#D97706",
        bad: "#D1292E",
      },
      fontFamily: {
        head: ["Poppins", "system-ui", "sans-serif"],
        body: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
