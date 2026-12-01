<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

return [
    // URL du moteur de détection installé dans votre réseau.
    'url' => env('DLP_URL', 'http://localhost:8080'),

    // Clé d'accès, si le moteur en exige une.
    'api_key' => env('DLP_API_KEY'),

    // Délai maximum d'une analyse, en secondes.
    'timeout' => env('DLP_TIMEOUT', 5),
];
