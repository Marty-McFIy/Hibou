// Titre de l'onglet : « (2) ntfy » devient « (2) Hibou · Alertes ».
const titre = Object.getOwnPropertyDescriptor(Document.prototype, "title");
Object.defineProperty(document, "title", {
  get() { return titre.get.call(document); },
  set(texte) { titre.set.call(document, texte.replace(/ntfy$/, "Hibou · Alertes")); },
});
