#!/usr/bin/env python

"""
This script updates the "Added At" date of movies and TV shows in a Plex library to match their "Originally Available At" date.
It connects to a Plex server using the provided URL and token, then iterates through the specified titles in the library,
updating the dates accordingly.
"""

from datetime import datetime
from functools import lru_cache

import helpers
from plexapi.exceptions import BadRequest, NotFound


@lru_cache(maxsize=1)
def get_oldest_date():
    config = helpers.get_config()
    oldest_date_str = config["dates"]["oldest"]
    return datetime.fromisoformat(oldest_date_str).astimezone()


@lru_cache(maxsize=1)
def current_time():
    return datetime.now().astimezone()


def update_date(item, date, name="", force=False):
    if not date:
        print(f"Skipping '{name if name else item.title}' because it has no date")
        return

    date = min(max(date.astimezone(), get_oldest_date()), current_time())
    added_at = getattr(item, "addedAt", None)
    updated_at = getattr(item, "updatedAt", None)
    if added_at is not None and updated_at is not None and added_at.date() == date.date() and updated_at.date() == date.date() and not force:
        print(f"Skipping '{name if name else item.title}' because its dates already match {date.date()}")
        return

    item.editField("addedAt", date.date(), locked=False)
    item.editField("updatedAt", date.date(), locked=False)
    print(f"Updated '{name if name else item.title}' with {date}")


def update_movie(movie, collections=None):
    update_date(movie, movie.originallyAvailableAt)

    if collections is not None:
        try:
            for collection in movie.collections:
                collections.setdefault(collection.tag, collection)
        except BadRequest as error:
            print(f"Could not load collections for '{movie.title}': {error}")


def update_collection(collection_tag):
    collection = collection_tag.collection()
    dates = [item.originallyAvailableAt for item in collection.items() if item.originallyAvailableAt]

    if not dates:
        print(f"Skipping '{collection.title}' because it has no dated items")
        return

    update_date(collection, min(dates), force=True)


def update_show(show):
    for episode in show.episodes():
        if episode.index == 1 and episode.parentIndex == 1:
            # update the show to use the date of the first episode
            update_date(show, episode.originallyAvailableAt, f"{show.title}", force=True)

        if episode.index == 1:
            # update the season to use the date of the first episode in the season
            season = show.season(season=episode.parentIndex)
            update_date(season, episode.originallyAvailableAt, f"{show.title} (Season {episode.parentIndex})", force=True)

        update_date(episode, episode.originallyAvailableAt, f"{show.title} (S{episode.parentIndex:02}E{episode.index:02}) - {episode.title}")


def main():
    plex_server = helpers.get_plex_server()
    collections = {}

    for item in helpers.get_media(plex_server):
        try:
            if item.type == "movie":
                update_movie(item, collections)
            elif item.type == "show":
                update_show(item)
        except NotFound as error:
            print(f"Skipping unavailable media item: {error}")

    for collection_tag in collections.values():
        update_collection(collection_tag)


if __name__ == "__main__":
    main()
