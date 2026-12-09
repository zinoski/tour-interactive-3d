## Activer l’espace promoteur partagé

La maquette est hébergée sur GitHub Pages. Pour partager les disponibilités, prix et fiches entre appareils, elle utilise une base Supabase avec des règles RLS. Sans cette configuration, l’interface reste en mode démonstration et aucun changement n’est partagé.

1. Créez un projet Supabase depuis votre compte.
2. Dans **SQL Editor**, exécutez le contenu de [schema.sql](schema.sql).
3. Dans **Authentication → Users**, créez un compte pour le promoteur. Copiez son UUID.
4. Dans le SQL Editor, autorisez ce compte :

   ```sql
   insert into public.promoter_admins (user_id)
   values ('UUID_DU_COMPTE_PROMOTEUR');
   ```

5. Dans les réglages API du projet, copiez l’URL du projet et sa clé **publishable** (ou ancienne clé **anon**). Remplissez ces deux valeurs dans [supabase-config.js](../supabase-config.js), puis publiez le changement sur GitHub.
6. Ouvrez la maquette, sélectionnez un appartement, cliquez sur **Espace promoteur**, connectez-vous, modifiez sa fiche et enregistrez.

Les fiches d’appartement sont publiques en lecture afin que les clients voient les disponibilités, le prix, l’architecture et les modes de paiement. N’y saisissez aucune note interne ou information personnelle. La clé `service_role` et toute clé secrète ne doivent jamais être mises dans le site ni partagées dans le chat.
