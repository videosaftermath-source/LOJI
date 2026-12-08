from core.bot.HelpEmbeds import NotYourPanel
from core.bot.emojis import *


ROLE_PICKERS = {
    "staffrole": "Rol de staff",
    "adminrole": "Rol de administración",
    "ecomaster": "Rol Game Master de economía (gacha y mascotas)",
}


def PermissionsItems(author: discord.Member, guild: discord.Guild, Config: dict | None) -> list:
    """The role pickers and the advanced-permissions menu of /config → Permisos."""
    from cogs.Configuration.Components.AdvancedPermissions import PermissionsDropdown

    Saved = (Config or {}).get("Permissions", {}) or {}
    Items = []
    for Key in ROLE_PICKERS:
        Ids = Saved.get(Key) or []
        if not isinstance(Ids, list):
            Ids = [Ids]
        Items.append(PermissionsUpdate(author, Key, [R for R in guild.roles if R.id in Ids]))
    Items.append(PermissionsDropdown(author))
    return Items


class PermissionsUpdate(discord.ui.RoleSelect):
    def __init__(
        self, author: discord.Member, type: str, roles: list[discord.Role] = []
    ):
        super().__init__(
            default_values=roles,
            placeholder=ROLE_PICKERS[type],
            min_values=0,
            max_values=25,
        )
        self.author = author

        self.typed = type
        self.roles = roles

    async def callback(self, interaction):
        from cogs.Configuration.Configuration import ConfigMenu, Options

        await interaction.response.defer()
        if interaction.user.id != self.author.id:
            return await interaction.followup.send(embed=NotYourPanel(), ephemeral=True)

        Key = f"Permissions.{self.typed}"
        if self.values:
            Change = {"$set": {Key: [role.id for role in self.values]}}
        else:
            Change = {"$unset": {Key: ""}}
        await interaction.client.config.update_one({"_id": interaction.guild.id}, Change, upsert=True)
        Updated = await interaction.client.config.find_one(
            {"_id": interaction.guild.id}
        )
        view = discord.ui.View()
        for Item in PermissionsItems(interaction.user, interaction.guild, Updated):
            view.add_item(Item)
        view.add_item(ConfigMenu(Options(Updated), interaction.user))
        await interaction.edit_original_response(
            view=view,
            embed=await PermissionsEmbed(
                interaction, Updated, discord.Embed(color=discord.Color.dark_embed())
            ),
        )


async def PermissionsEmbed(
    interaction: discord.Interaction, Config: dict, embed: discord.Embed
):
    Config = await interaction.client.config.find_one({"_id": interaction.guild.id})
    if not Config:
        Config = {"Permissions": {}}
    StaffRole = (
        ", ".join(
            f"<@&{int(Role)}>"
            for Role in Config.get("Permissions", {}).get("staffrole") or []
        )
        or "Sin configurar"
    )

    AdminRole = (
        ", ".join(
            f"<@&{int(Role)}>"
            for Role in Config.get("Permissions", {}).get("adminrole") or []
        )
        or "Sin configurar"
    )
    embed.set_author(name=f"{interaction.guild.name}", icon_url=interaction.guild.icon)
    embed.set_thumbnail(url=interaction.guild.icon)
    EcoMaster = (
        ", ".join(
            f"<@&{int(Role)}>"
            for Role in Config.get("Permissions", {}).get("ecomaster") or []
        )
        or "Sin configurar"
    )
    embed.description = (
        "> Qué roles cuentan como **staff** y como **administración** para los comandos del bot.\n"
        "> El **Game Master de economía** maneja el gacha y las mascotas con `/eco-gm`, sin ser administrador.\n"
    )
    value = (
        f"{Emojis.replytop} `Rol de staff:` {StaffRole} \n"
        f"{Emojis.replymiddle} `Rol de administración:` {AdminRole}\n"
        f"{Emojis.replybottom} `Game Master de economía:` {EcoMaster}"
    )
    if len(value) > 1021:
        value = value[:1018] + "..."

    embed.add_field(
        name=f"{Emojis.permissions} Permisos",
        value=value,
        inline=False,
    )
    return embed
