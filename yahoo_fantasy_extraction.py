"""
Script to pull key fantasy hockey data from Yahoo using the yahoo_fantasy_api
library.  The script authenticates using the oauth2.json file generated from
the OAuth flow, then exports your league settings, standings, team roster and
available free agents to a series of text files.  It assumes you are playing
in a single Yahoo NHL league for the 2025 season.

Before running this script you will need to:

  1. Install the dependencies:
       pip install yahoo_oauth yahoo_fantasy_api

  2. Place your oauth2.json file (containing your consumer key, secret,
     access token and refresh token) in the same directory as this script.

  3. Adjust the seasons list if you want a different year, and modify the
     positions you wish to retrieve free agents for.

Running the script will produce the following files in the current working
directory:

  - league_settings.txt    : JSON formatted league settings
  - league_standings.txt   : JSON formatted league standings
  - team_roster.txt        : JSON formatted roster for your team on the current
                             date
  - free_agents_<pos>.txt  : JSON formatted list of free agents for each
                             starting roster position (e.g. free_agents_C.txt)

Note: The yahoo_fantasy_api library returns Python dictionaries and lists.  In
order to make the data human-readable, the script writes each object to its
own text file using JSON formatting with indentation.
"""

import datetime
import json
from typing import List, Dict, Any

from yahoo_oauth import OAuth2
from yahoo_fantasy_api.game import Game


def write_json_to_file(filename: str, data: Any) -> None:
    """Write Python data as pretty JSON to the specified file."""
    with open(filename, "w", encoding="utf-8") as fp:
        fp.write(json.dumps(data, indent=2))


def main() -> None:
    """Authenticate and export league information, roster and free agents."""
    # Initialize OAuth session from the oauth2.json file.  This file must
    # contain consumer_key, consumer_secret, access_token, refresh_token and
    # token_type fields.  See the yahoo_oauth documentation for details.
    oauth = OAuth2(None, None, from_file="oauth2.json")
    # Refresh the token if it has expired to avoid 401 responses.
    if not oauth.token_is_valid():
        oauth.refresh_access_token()

    # Construct a Game object for NHL.  The code 'nhl' automatically selects
    # the current NHL season.  To access historical seasons, use the
    # corresponding numeric game ID instead (e.g. '396' for 2013).
    game = Game(oauth, "nhl")

    # Find all league IDs for the specified season(s).  Adjust the season list
    # if you need to look up a different year.  We default to the current
    # calendar year to match the ongoing season.
    current_year = datetime.date.today().year
    seasons = [str(current_year)]
    league_ids: List[str] = game.league_ids(seasons=seasons)
    if not league_ids:
        raise RuntimeError(
            f"No NHL leagues found for the seasons {seasons}. "
            "Check that your oauth2.json is valid and you are a member of an NHL league."
        )
    # For this script we use the first league ID returned.  If you play in
    # multiple leagues, you could iterate over league_ids or choose a specific
    # league here.
    league_id: str = league_ids[0]

    # Build a League object to access league-level APIs.
    league = game.to_league(league_id)

    # Export league settings.  This includes scoring type, roster positions,
    # playoff rules and more.  See the Yahoo API documentation for full field
    # descriptions.
    settings: Dict[str, Any] = league.settings()
    write_json_to_file("league_settings.txt", settings)

    # Export league standings.  This provides ranking, win/loss/ties and other
    # information for each team in the league.
    standings: List[Dict[str, Any]] = league.standings()
    write_json_to_file("league_standings.txt", standings)

    # Determine your own team key in this league and construct a Team object.
    team_key: str = league.team_key()
    team = league.to_team(team_key)

    # Export your team's roster for today.  We use the current date for daily
    # roster leagues (like NHL) so that the roster reflects your active lineup.
    today = datetime.date.today()
    roster: List[Dict[str, Any]] = team.roster(day=today)
    write_json_to_file("team_roster.txt", roster)

    # Determine the positions defined for starting lineups from the league
    # settings.  Roster positions is a list of dicts such as
    # {"position": "C", "count": 2}.  We will query free agents for each
    # position that is not a bench or injured slot.
    roster_positions: List[Dict[str, Any]] = settings.get("roster_positions", [])
    # Define positions that do not represent on-field positions (bench, injured)
    exclude_positions = {"BN", "IR", "IR+", "Util", "G"}
    for pos_info in roster_positions:
        position = pos_info.get("position")
        if not position or position in exclude_positions:
            continue
        try:
            free_agents: List[Dict[str, Any]] = league.free_agents(position)
        except Exception as ex:
            # If the API returns an error for this position, skip it.
            print(f"Skipping free agents for position {position}: {ex}")
            continue
        # Write free agents to a file specific to this position.
        filename = f"free_agents_{position}.txt"
        write_json_to_file(filename, free_agents)


if __name__ == "__main__":
    main()
