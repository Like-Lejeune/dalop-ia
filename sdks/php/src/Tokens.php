<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk;

/** Outils sur les jetons de masquage ([PERSONNE_1], [TELEPHONE_2]...). */
final class Tokens
{
    public const PATTERN = '/\[([A-Z]+)_(\d+)\]/';

    /**
     * Remet les vraies valeurs à la place des jetons, en local, sans réseau.
     *
     * @param array<string, string> $mapping
     */
    public static function restore(string $text, array $mapping): string
    {
        if ($mapping === []) {
            return $text;
        }

        return (string) preg_replace_callback(
            self::PATTERN,
            fn (array $m) => $mapping[$m[0]] ?? $m[0],
            $text,
        );
    }
}
