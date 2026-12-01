<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk\Exceptions;

/** Le moteur ne répond pas : ne pas envoyer le contenu à l'IA dans ce cas. */
final class DlpUnavailableException extends DlpException
{
}
