package fr.duneau.wilson;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.provider.ContactsContract.CommonDataKinds.Nickname;
import android.provider.ContactsContract.CommonDataKinds.Phone;
import android.provider.ContactsContract.Data;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Le répertoire du téléphone (réponse de Timothée du 28/11/26, 19h02 : « Oui. Je veux bien, oui. ») : Wilson peut appeler
 * les gens de ses contacts, pas seulement ses clients. Lecture seule, sur le téléphone : seuls les noms et numéros qui
 * correspondent au nom demandé sont rendus à la page (8 au plus), jamais tout le répertoire.
 */
final class Repertoire {
    private Repertoire() { }

    private static final Set<String> VIDES = new HashSet<>(Arrays.asList("mon", "ma", "mes", "le", "la", "les", "l", "de", "du", "des", "d", "a", "au"));

    /** Sans accent, minuscules, mots séparés par une espace (comme nomRepertoire dans js/crm.js). */
    static String plat(String s) {
        if (s == null) return "";
        String t = Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT);
        return t.replaceAll("[^a-z0-9]+", " ").trim();
    }

    static List<String> mots(String s) {
        List<String> l = new ArrayList<>();
        for (String m : plat(s).split(" ")) if (!m.isEmpty() && !VIDES.contains(m)) l.add(m);
        return l;
    }

    /** Les contacts dont le nom affiché ou le surnom contient tous les mots demandés : {"autorisation":true,"contacts":[{nom,tel}]}. */
    static JSONObject chercher(Context c, String nom) throws JSONException {
        JSONObject r = new JSONObject();
        JSONArray l = new JSONArray();
        r.put("autorisation", true);
        r.put("contacts", l);
        List<String> q = mots(nom);
        if (q.isEmpty()) return r;
        ContentResolver cr = c.getContentResolver();
        Map<Long, String> surnoms = new HashMap<>();
        try (Cursor k = cr.query(Data.CONTENT_URI, new String[] { Data.CONTACT_ID, Nickname.NAME },
                Data.MIMETYPE + "=?", new String[] { Nickname.CONTENT_ITEM_TYPE }, null)) {
            while (k != null && k.moveToNext()) {
                String s = k.getString(1);
                if (s != null) surnoms.merge(k.getLong(0), s, (x, y) -> x + " " + y);
            }
        }
        Map<Long, JSONObject> vus = new LinkedHashMap<>();
        Map<Long, Integer> rangs = new HashMap<>();
        try (Cursor k = cr.query(Phone.CONTENT_URI,
                new String[] { Phone.CONTACT_ID, Phone.DISPLAY_NAME, Phone.NUMBER, Phone.TYPE, Phone.IS_SUPER_PRIMARY },
                null, null, Phone.DISPLAY_NAME + " ASC")) {
            while (k != null && k.moveToNext()) {
                long id = k.getLong(0);
                String n = k.getString(1), tel = k.getString(2);
                if (n == null || tel == null || tel.replaceAll("[^0-9]", "").length() < 3) continue;
                if (!new HashSet<>(mots(n + " " + surnoms.getOrDefault(id, ""))).containsAll(q)) continue;
                // un seul numéro par personne : le numéro préféré, sinon le portable, sinon le premier
                int rang = k.getInt(4) != 0 ? 3 : k.getInt(3) == Phone.TYPE_MOBILE ? 2 : 1;
                Integer avant = rangs.get(id);
                if (avant != null && avant >= rang) continue;
                if (avant == null && vus.size() >= 8) continue;
                JSONObject o = new JSONObject();
                o.put("nom", n);
                o.put("tel", tel);
                vus.put(id, o);
                rangs.put(id, rang);
            }
        }
        for (JSONObject o : vus.values()) l.put(o);
        return r;
    }
}
