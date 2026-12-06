/* Public, non-secret config. Never commit an API key here: this repo is public.
   Put a key in this browser only: PubMed tab > API key box (saved to localStorage).
   For a private deployment, set window.ARTEMIS_CONFIG.ncbiApiKey before this file loads. */
window.ARTEMIS_CONFIG = Object.assign({
  ncbiApiKey: "",                       /* optional; lifts the limit from 3 to 10 requests/s */
  ncbiEmail: "",                        /* optional contact address NCBI asks tools to send */
  ncbiTool: "artemis-command-center"
}, window.ARTEMIS_CONFIG || {});
