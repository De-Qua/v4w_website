"""
Ogni volta che si cambia qualcosa da terminale
flask db migrate
flask db upgrade

Se dà errori provare
flask db stamp head
flask db migrate
flask db upgrade
"""
import warnings
from app import db
import pdb
import datetime
from sqlalchemy import CheckConstraint
from flask_security import RoleMixin, UserMixin
from flask_security import utils
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import validates
from flask_jwt_extended import create_access_token
from geoalchemy2.types import Geometry
from geoalchemy2.shape import to_shape
from werkzeug.security import check_password_hash
import shapely
from shapely import geometry

import opening_hours as oh
#from app.token_helper import add_token_to_database
# # TODO: FUTUREWARNING
# .format is deprecated
# dovremmo cambiare a
#return _prepare_from_string(" ".join(pjargs))
#
# /opt/anaconda3/lib/python3.7/site-packages/pyproj/crs/crs.py:55: FutureWarning: '+init=<authority>:<code>' syntax is deprecated. '<authority>:<code>' is the preferred initialization method. When making the change, be mindful of axis order changes:
# https://pyproj4.github.io/pyproj/stable/gotchas.html#axis-order-changes-in-proj-6
# return _prepare_from_string(" ".join(pjargs))

"""
Tabella per collegamento molti-a-molti POI-Types
"""
poi_types = db.Table("poi_types",
                     db.Column("poi_id", db.Integer, db.ForeignKey("poi.id", ondelete="CASCADE"), primary_key=True),
                     db.Column("type_id", db.Integer, db.ForeignKey("poi_category_type.id"), primary_key=True)
                     )

# """
# Tabella per collegamento molti-a-molti Area-Street
# """
# area_streets = db.Table("area_streets",
#     db.Column("area_id", db.Integer, db.ForeignKey("area.id"),primary_key=True),
#     db.Column("street_id", db.Integer, db.ForeignKey("street.id"),primary_key=True)
#     )
#
# """
# Tabella per collegamento molti-a-molti Street-Neighborhood
# """
# streets_neighborhoods = db.Table("streets_neighborhoods",
#     db.Column("street_id", db.Integer, db.ForeignKey("street.id"),primary_key=True),
#     db.Column("neighborhood_id", db.Integer, db.ForeignKey("neighborhood.id"),primary_key=True)
#     )

"""
Location indica un punto sulla mappa.
"""


class Location(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    latitude = db.Column(db.Float, index=True, nullable=False)
    longitude = db.Column(db.Float, index=True, nullable=False)
    # TODO: Guarda questo: https://geoalchemy-2.readthedocs.io/en/latest/orm_tutorial.html
    # oppure questo: https://geoalchemy-2.readthedocs.io/en/latest/orm_tutorial.html
    # street_id = db.Column(db.Integer,db.ForeignKey("street.id"))
    # neighborhood_id = db.Column(db.Integer,db.ForeignKey("neighborhood.id"),nullable=False)
    # housenumber = db.Column(db.String(8),index=True)
    # shape = db.Column(db.PickleType,nullable=False)
    shape = db.Column(Geometry('POINT'), nullable=False)
    pois = db.relationship("Poi", backref="location", lazy="dynamic")
    address = db.relationship("Address", backref="location", lazy="dynamic")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.longitude and self.latitude:
            self.shape = f'POINT ({self.longitude} {self.latitude})'
        elif type(self.shape) is str:
            repr_point = shapely.wkt.loads(self.shape).representative_point()
            self.longitude = repr_point.x
            self.latitude = repr_point.y
        elif type(self.shape) in [geometry.linestring.LineString, geometry.point.Point]:
            repr_point = self.shape.representative_point()
            self.longitude = repr_point.x
            self.latitude = repr_point.y
            self.shape = repr_point.to_wkt()

    # def __repr__(self):
    #     return self._repr(id=self.id,
    #                       latitude=self.latitude,
    #                       longitude=self.longitude)
    #
    # # cosa ritorniamo da __str__
    # def __str__(self):
    #     return f"{self.longitude}, {self.latitude}"
    #
    def get_description(self):
        try:
            return fillDictionary(
                modelName='Location',
                id=self.id,
                latitude=self.latitude,
                longitude=self.longitude,
                address=f"{self.neighborhood.name} {self.address[0].housenumber}" if self.address else "",
                housenumber=self.address[0].housenumber if self.address else "",
                street=self.street.name if self.street else "",
                neighborhood=self.neighborhood.name if self.neighborhood else "",
                #shape=to_shape(self.shape),
                street_obj=self.street.get_description() if self.street else "",
                neighborhood_obj=self.neighborhood.get_description() if self.neighborhood else ""
            )
        except:
            return self.__repr__()


class Address(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    housenumber_num = db.Column(db.Integer, nullable=False)
    housenumber_sub = db.Column(db.String(1))
    housenumber = db.Column(db.String(8), index=True)
    address_neigh = db.Column(db.String(64), index=True)
    address_street = db.Column(db.String(128), index=True)
    location_id = db.Column(db.Integer, db.ForeignKey("location.id"), nullable=False)

    # def __init__(self, **kwargs):
    #     super(Address, self).__init__(**kwargs)
    #     # initialize address_neigh and address_street
    #     housenumber = self.housenumber_num
    #     if self.housenumber_sub:
    #         housenumber += f'/{self.housenumber_sub}'
    #     self.housenumber = housenumber
    #     self.address_neigh = f"{self.location.neighborhood.name} {housenumber}"
    #     self.address_street = f"{self.location.street.name} {housenumber}"

    def get_description(self):
        try:
            return fillDictionary(
                modelName='Location',
                id=self.id,
                latitude=self.latitude,
                longitude=self.longitude,
                address=f"{self.neighborhood.name} {self.housenumber}" if self.housenumber else "",
                housenumber=self.housenumber,
                street=self.street.name if self.street else "",
                neighborhood=self.neighborhood.name if self.neighborhood else "",
                address_neigh=self.address_neigh if self.address_neigh else None,
                address_street=self.address_street if self.address_street else None,
                location_id=self.location.id,
                street_obj=self.street.get_description() if self.street else "",
                neighborhood_obj=self.neighborhood.get_description() if self.neighborhood else ""
            )
        except:
            return self.__repr__()


"""
Area indica una zona (senza vincoli rispetto alle altre zone o sestieri)
che puo essere un sottoinsieme di un sestiere o appartenere a piu sestieri
Esempio: Santa Marta, Baia del Re
"""


class Area(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), index=True, nullable=False)
    # shape = db.Column(db.PickleType)
    shape = db.Column(Geometry('MULTIPOLYGON'), nullable=False)
    streets = db.relationship(
        "Street",
        primaryjoin='func.ST_Intersects(foreign(Area.shape), Street.shape).as_comparison(1, 2)',
        # lazy="dynamic",
        # backref=db.backref("area", lazy="dynamic"),
        backref=db.backref("area", uselist=True),
        viewonly=True,
        uselist=True
    )
    locations = db.relationship(
        "Location",
        primaryjoin='func.ST_Intersects(foreign(Area.shape), Location.shape).as_comparison(1, 2)',
        backref=db.backref("area", uselist=True),
        viewonly=True,
        uselist=True
    )

    def __repr__(self):
        return self._repr(id=self.id,
                          name=self.name)

    def __str__(self):
        return self.name

    def get_description(self):
        return fillDictionary(
            #modelName='Area', # c'è già esterno
            id=self.id,
            name=self.name
            #shape=to_shape(self.shape) #is not JSON serializable
        )


"""
Strade intere (senza numeri)
Hanno:
 - nome: nome della strada
 - nome_alt: nome alternativo usato per la ricerca
 - neighborhood_id: relazione con i sestieri a cui appartiene
 - shape: un poligono che ha la forma della strada
 - locations: la relazione con la tabella degli indirizzi (uno a molti)
"""


class Street(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), index=True, nullable=False)
    name_alt = db.Column(db.String(64), index=True)
    name_spe = db.Column(db.String(64), index=True)
    name_den = db.Column(db.String(64), index=True)
    shape = db.Column(Geometry('MULTIPOLYGON'), nullable=False)
    # shape = db.Column(db.PickleType, unique=True,nullable=False) # db.Column(db.String(512)) #opzione 2 con una stringa json
    locations = db.relationship(
        "Location",
        primaryjoin='func.ST_Intersects(foreign(Street.shape), Location.shape).as_comparison(1, 2)',
        backref=db.backref("street", uselist=False),
        viewonly=True,
        uselist=True
        )
    # locations = db.relationship("Location", backref="street", lazy="dynamic")
    neighborhoods = db.relationship(
        "Neighborhood",
        primaryjoin='func.ST_Intersects(foreign(Street.shape), Neighborhood.shape).as_comparison(1, 2)',
        lazy="dynamic",
        backref=db.backref("street", lazy="dynamic"),
        viewonly=True,
        uselist=True
        )
    score = db.Column(db.Integer, nullable=False, default=0)
    # check constraint serve per dare dei constraint alla tabella, questi vengono controllati a db.session.commit()
    __table_args__ = (CheckConstraint(db.and_(0 <= score, score <= 100), name="check_score"),)

    def add_neighborhood(self, neighborhood):
        if not self.belongs(neighborhood):
            self.neighborhoods.append(neighborhood)

    def remove_neighborhood(self, neighborhood):
        if self.belongs(neighborhood):
            self.neighborhoods.remove(neighborhood)

    def belongs(self, neighborhood):
        return self.neighborhoods.filter(streets_neighborhoods.c.neighborhood_id == neighborhood.id).count() > 0

    def __repr__(self):
        return self._repr(id=self.id,
                          name=self.name,
                          neighborhood=[n.name for n in self.neighborhoods]
                          )

    def __str__(self):
        return self.name

    def get_description(self):
        #        try:
        return fillDictionary(
            modelName='Street',
            id=self.id,
            name=self.name,
            name_alt=self.name_alt if self.name_alt else None,
            name_spe=self.name_spe,
            name_den=self.name_den,
            neighborhoods_dict=[n.get_description() for n in self.neighborhoods],
            neighborhoods=[n.name for n in self.neighborhoods]
        )
        #"{name} ({neighborhood})".format(name=self.name,neighborhood=', '.join(all_neighb))
#        except:
#            return self.__repr__()


"""
Sestieri:
 - name: nome del sestiere (consideriamo anche Sant'Elena e le isole)
 - zipcode: codice di avviamento postale del sestiere
 - streets: relazione con le strade in quel sestiere (molti a molti)
"""


class Neighborhood(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), index=True, nullable=False)
    zipcode = db.Column(db.Integer, nullable=False)
    shape = db.Column(Geometry('MULTIPOLYGON'), nullable=False)
    # shape = db.Column(db.PickleType,nullable=False)
    # streets = db.relationship(
    #     "Street",
    #     secondary=streets_neighborhoods,
    #     lazy="dynamic",
    #     backref=db.backref("neighborhoods", lazy="dynamic")
    #     )
    # locations = db.relationship(
    #     "Location",
    #     backref="neighborhood", lazy="dynamic"
    #     )
    streets = db.relationship(
        "Street",
        primaryjoin='func.ST_Intersects(foreign(Neighborhood.shape), Street.shape).as_comparison(1, 2)',
        # secondary=streets_neighborhoods,
        backref=db.backref("neighborhood", uselist=True),
        lazy="dynamic",
        viewonly=True,
        uselist=True
    )
    locations = db.relationship(
        "Location",
        primaryjoin='func.ST_Intersects(foreign(Neighborhood.shape), Location.shape).as_comparison(1, 2)',
        backref=db.backref("neighborhood", uselist=False),
        lazy="dynamic",
        viewonly=True,
        uselist=True
    )

    # def __repr__(self):
    #     return self._repr(id=self.id,
    #                       name=self.name,
    #                       zipcode=self.zipcode
    #                       )
    # fuzzywuzzy relies on this for the matching
    def __str__(self):
        return self.name

    def get_description(self):
        return fillDictionary(
            modelName='Neighborhood',
            id=self.id,
            name=self.name,
            zipcode=self.zipcode
            #shape=to_shape(self.shape) #is not JSON serializable
        )


"""
POI = Punti di Interesse
Comprende bar, caffe, negozi, chiese, ecc.
 - name: nome
 - location_id:
"""


class Poi(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), index=True)
    name_alt = db.Column(db.String(128), index=True)
    location_id = db.Column(db.Integer, db.ForeignKey("location.id"), nullable=False)
    categorytype_id = db.Column(db.Integer, db.ForeignKey("poi_category_type.id"))
    opening_hours = db.Column(db.String(256))
    wheelchair = db.Column(db.String(8))
    toilets = db.Column(db.Boolean)
    toilets_wheelchair = db.Column(db.Boolean)
    wikipedia = db.Column(db.String(128))
    atm = db.Column(db.Boolean)
    phone = db.Column(db.String(32))
    last_change = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=False)
    types = db.relationship("PoiCategoryType",
                            secondary=poi_types,
                            lazy="dynamic",
                            backref=db.backref("pois", lazy="dynamic")
                            )
    names = db.relationship("PoiName", backref="poi", lazy="dynamic",
                            cascade="all, delete-orphan", passive_deletes=True)
    score = db.Column(db.Integer, nullable=False, default=0)
    osm_type = db.Column(db.String(8))
    osm_id = db.Column(db.BigInteger, nullable=True)
    osm_other_tags = db.Column(db.String)
    ## UNCOMMENT WHEN READY TO UPDATE DB
    osm_tags = db.Column(JSONB)
    __table_args__ = (
        CheckConstraint(db.and_(0 <= score, score <= 100), name="check_score"),
        db.UniqueConstraint("osm_type", "osm_id", name="uq_poi_osm_type_osm_id"),
    )

    def open_status(self):
        """
        Return True if open, False if close, None if not parsed and as second element the next change
        """
        is_open = None
        next_change = None
        if not self.opening_hours:
            return is_open, next_change
        
        try:
            o_h = oh.OpeningHours(self.opening_hours, country="IT", coords=(45.43781139259761, 12.329813434940968))
        except:
            # Parsing failed
            return is_open, next_change
        
        is_open = None if o_h.is_unknown() else o_h.is_open()
        next_change = None if o_h.is_unknown() else o_h.next_change()
        
        return is_open, next_change
 
    def add_type(self, type):
        if not self.is_type(type):
            self.types.append(type)

    def remove_type(self, type):
        if self.is_type(type):
            self.types.remove(type)

    def is_type(self, type):
        return self.types.filter(poi_types.c.type_id == type.id).count() > 0

    def get_description(self):
        try:
            # types=[t.__str__() for t in self.types]
            return fillDictionary(
                modelName='Poi',
                id=self.id,
                name=self.name,
                location_id=self.location.id,
                location=self.location.get_description(),
                opening_hours=self.opening_hours,
                wheelchair=self.wheelchair,
                toilets=self.toilets,
                toilets_wheelchair=self.toilets_wheelchair,
                wikipedia=self.wikipedia,
                atm=self.atm,
                phone=self.phone,
                last_change=self.last_change,
                types_dict=[t.get_description() for t in self.types],
                types=[t.name + ", " + t.category.name for t in self.types],
                address_street="{}".format(self.location.address[0].address_street if self.location.address else self.location),
                address_neigh="{}".format(self.location.address[0].address_neigh if self.location.address else self.location),
                osm_type=self.osm_type,
                osm_id=self.osm_id,
                osm_other_tags=self.osm_other_tags,
                osm_tags = self.osm_tags
                )
        except:
            return self.__repr__()

    def __repr__(self):
        return self._repr(id=self.id,
                          name=self.name,
                          types=[t.__str__() for t in self.types]
                          )

    def __str__(self):
        if self.name:
            return self.name
        else:
            return "No name for POI {}".format(self.id)

class PoiName(db.Model):
    """
    Alternative names of a POI, from OSM tags such as alt_name, old_name, short_name,
    loc_name, official_name and name:<lang> (e.g. name:vec)
    """
    """
    Alternative names of a POI, from OSM tags such as alt_name, old_name, short_name,
    loc_name, official_name and name:<lang> (e.g. name:vec)
    """
    id = db.Column(db.Integer, primary_key=True)
    poi_id = db.Column(db.Integer, db.ForeignKey("poi.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(256), nullable=False, index=True)
    # 'alt', 'old', 'short', 'loc', 'official' or 'lang'
    kind = db.Column(db.String(16), nullable=False)
    # language code, only for kind='lang' (it, en, vec, ...)
    lang = db.Column(db.String(8))

    def __repr__(self):
        return self._repr(id=self.id, poi_id=self.poi_id, name=self.name, kind=self.kind, lang=self.lang)
class PoiCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(32), index=True, unique=True, nullable=False)
    types = db.relationship("PoiCategoryType", backref="category", lazy="dynamic")

    def __repr__(self):
        return self._repr(id=self.id,
                          name=self.name,
                          types=[t.name for t in self.types]
                          )

    def __str__(self):
        return self.name


class PoiCategoryType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(32), index=True, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("poi_category.id"), nullable=False)
    subtype = db.Column(db.String(32), index=True)

    def __repr__(self):
        return self._repr(id=self.id,
                          name=self.name,
                          subtype=self.subtype,
                          category=self.category.name
                          )

    def __str__(self):
        return "{name} ({category})".format(
            name=self.name, category=self.category)

    def get_description(self):
        return fillDictionary(
            modelName="Type",
            id=self.id,
            name=self.name
        )


def fillDictionary(**kwargs):
    dict_description = {}
    #pdb.set_trace()
    for key, value in kwargs.items():
        dict_description[key] = value
    return dict_description


def get_closest_object(class_object: str, shape):
    if class_object.lower() == 'neighborhood':
        model = Neighborhood
    elif class_object.lower() == 'street':
        model = Street
    elif class_object.lower() == 'area':
        model = Area
    else:
        warnings.warn(f'Model {class_object} not supported')
        return None


###
# MODELS FOR USERS
###

roles_users_table = db.Table('roles_users',
                             db.Column('users_id', db.Integer(), db.ForeignKey('users.id')),
                             db.Column('roles_id', db.Integer(), db.ForeignKey('roles.id')),
                             info={'bind_key': 'internal', 'tablename': 'roles_users'})


class Users(db.Model, UserMixin):
    __tablename__ = 'users'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    email = db.Column(db.String(255), unique=True)
    password = db.Column(db.String(160))
    active = db.Column(db.Boolean(), default=False)
    confirmed_at = db.Column(db.DateTime())
    roles = db.relationship('Roles', secondary=roles_users_table, backref=db.backref('user', lazy=True))
    tokens = db.relationship('Tokens', lazy=True, backref=db.backref('user', lazy=True))

    def __repr__(self):
        return self._repr(id=self.id,
                          email=self.email
                          )

    def __str__(self):
        return self.email
    # def create_token(self, expiration=datetime.timedelta(minutes=10), token_type='base'):
    #     identity_for_token = {'id': self.id,
    #                           'type': token_type}
    #     token_expiration = datetime.datetime.utcnow()+expiration
    #     access_token = create_access_token(identity=identity_for_token,
    #                                        expires_delta=expiration)
    #     add_token_to_database(access_token, self)
    #     return access_token
    
    def check_password(self, psw):
        return utils.verify_password(psw, self.password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'active': self.active,
            'confirmed_at': self.confirmed_at,
            'roles': self.roles
        }


class Roles(db.Model, RoleMixin):
    __tablename__ = 'roles'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True)
    description = db.Column(db.String(255))

    def __str__(self):
        return self.name

    def __hash__(self):
        return hash(self.name)


class Tokens(db.Model):
    __tablename__ = 'tokens'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    token = db.Column(db.String(500))
    jti = db.Column(db.String(36))
    token_type_id = db.Column(db.Integer(), db.ForeignKey('token_types.id'), nullable=False)
    user_id = db.Column(db.Integer(), db.ForeignKey('users.id'), nullable=False)
    revoked = db.Column(db.Boolean())
    expires = db.Column(db.DateTime())
    api_counter = db.relationship('TokenApiCounters', lazy=True, cascade="all, delete-orphan", backref=db.backref('token', lazy=True))

    def to_dict(self):
        return {
            'token_id': self.id,
            'jti': self.jti,
            'token_type': self.token_type,
            #'user_identity': self.user_identity,
            'revoked': self.revoked,
            'expires': self.expires
        }


types_apis_table = db.Table('types_apis',
                            db.Column('token_types_id', db.Integer(), db.ForeignKey('token_types.id')),
                            db.Column('apis_id', db.Integer(), db.ForeignKey('apis.id')),
                            info={'bind_key': 'internal', 'tablename': 'types_apis'})


class TokenTypes(db.Model):
    __tablename__ = 'token_types'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    type = db.Column(db.String(80), unique=True)
    tokens = db.relationship('Tokens', lazy=True, backref=db.backref('type', lazy=True))
    permissions = db.relationship('Apis', secondary=types_apis_table, backref=db.backref('token', lazy=True))

    def __repr__(self):
        return self._repr(id=self.id,
                          type=self.type
                          )

    def __str__(self):
        return self.type


class Apis(db.Model):
    __tablename__ = 'apis'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True)
    path = db.Column(db.String(100))
    api_counter = db.relationship('TokenApiCounters', lazy=True, cascade="all, delete-orphan", backref=db.backref('api', lazy=True))

    def __str__(self):
        return self.name

    # we use this to create a dictionary
    # that will be passed to the API
    # should be json-like
    # I think, there is no need for back-refs
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'path': self.path,
        }


class TokenApiCounters(db.Model):
    __tablename__ = 'token_api_counters'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    token_id = db.Column(db.Integer(), db.ForeignKey('tokens.id'), nullable=False)
    api_id = db.Column(db.Integer(), db.ForeignKey('apis.id'), nullable=False)
    count = db.Column(db.Integer(), nullable=False, default=0)


class Languages(db.Model):
    __tablename__ = 'languages'
    __bind_key__ = 'config_data'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(30), unique=True)
    code = db.Column(db.String(5), unique=True)
    translations = db.relationship('ErrorTranslations', lazy=True, cascade="all, delete-orphan", backref=db.backref('language', lazy=True))

    def __str__(self):
        return f"{self.code} - {self.name}"

    # we use this to create a dictionary
    # that will be passed to the API
    # should be json-like
    # I think, there is no need for back-refs
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code
        }


class ErrorGroups(db.Model):
    __tablename__ = 'error_groups'
    __bind_key__ = 'config_data'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(10), unique=True)
    codes = db.relationship('ErrorCodes', lazy=True, backref=db.backref('group', lazy=True))

    def __str__(self):
        return self.name


class ErrorCodes(db.Model):
    __tablename__ = 'error_codes'
    __bind_key__ = 'config_data'
    id = db.Column(db.Integer(), primary_key=True)
    code = db.Column(db.Integer(), unique=True)
    description = db.Column(db.String(100))
    group_id = db.Column(db.Integer(), db.ForeignKey('error_groups.id'))
    translations = db.relationship('ErrorTranslations', lazy=True, cascade="all, delete-orphan", backref=db.backref('code', lazy=True))

    def __str__(self):
        return f"{self.code} - {self.description}"


class ErrorTranslations(db.Model):
    __tablename__ = 'error_translation'
    __bind_key__ = 'config_data'
    id = db.Column(db.Integer(), primary_key=True)
    code_id = db.Column(db.Integer(), db.ForeignKey('error_codes.id'))
    language_id = db.Column(db.Integer(), db.ForeignKey('languages.id'))
    message = db.Column(db.String(200))


class ShortURL(db.Model):
    __tablename__ = 'short_url'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    endpoint = db.Column(db.String(50))
    shortcode = db.Column(db.String(25))
    payload = db.Column(db.Text(), nullable=False)
    count = db.Column(db.Integer(), nullable=False, default=0)
    generation_date = db.Column(db.DateTime)
    expiration_date = db.Column(db.DateTime)


class ShortURLCounter(db.Model):
    __tablename__ = 'short_url_counter'
    __bind_key__ = 'internal'
    id = db.Column(db.Integer(), primary_key=True)
    shorturl_id = db.Column(db.Integer, db.ForeignKey('short_url.id'))
    time = db.Column(db.DateTime)

###
# FLASK USAGE
###


class FlaskUsage(db.Model):
    __tablename__ = 'flask_usage'
    __bind_key__ = 'collected_data'

    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(256))
    ua_browser = db.Column(db.String(16))
    ua_language = db.Column(db.String(16))
    ua_platform = db.Column(db.String(16))
    ua_version = db.Column(db.String(16))
    blueprint = db.Column(db.String(16))
    view_args = db.Column(db.String(64))
    status = db.Column(db.Integer)
    remote_addr = db.Column(db.String(24))
    xforwardedfor = db.Column(db.String(24))
    authorization = db.Column(db.Boolean)
    ip_info = db.Column(db.String(1024))
    path = db.Column(db.String(32))
    speed = db.Column(db.Float)
    datetime = db.Column(db.DateTime)
    username = db.Column(db.String(128))
    track_var = db.Column(db.String(128))

####
# TABELLA INIZIATIVE E VOTI
####


class Ideas(db.Model):
    __tablename__ = 'ideas'  # nome della tabella nel file ideas.db
    __bind_key__ = 'collected_data'  # bind per SQLAlchemy del file ideas.db

    id = db.Column(db.Integer(), primary_key=True)
    idea_title = db.Column(db.String(128))
    idea_short_description = db.Column(db.String(256))
    num_of_votes = db.Column(db.Integer)
    # basic methods

    def __repr__(self):
        return self._repr(id=self.id,
                          title=self.idea_title,
                          description=self.idea_short_description,
                          votes=self.num_of_votes
                          )

    def __str__(self):
        return "{}, {}".format(self.idea_title, self.idea_short_description)
    # get and set

    def get_id(self):
        return self.id

    def get_title(self):
        return self.idea_title

    def set_title(self, new_title):
        self.idea_title = new_title

    def get_description(self):
        return self.idea_short_description

    def set_description(self, new_description):
        self.idea_short_description = new_description

    def get_num_of_votes(self):
        return self.num_of_votes

    def set_num_of_votes(self, new_num):
        self.num_of_votes = new_num
    # up- or down-vote

    def upvote(self):
        self.num_of_votes += 1

    def downvote(self):
        self.num_of_votes -= 1

######
# TABELLE PER FEEDBACK E ERRORI
######


class Feedbacks(db.Model):
    __tablename__ = "feedbacks"
    __bind_key__ = "collected_data"

    id = db.Column(db.Integer(), primary_key=True)
    version = db.Column(db.String(16))
    datetime = db.Column(db.DateTime)
    name = db.Column(db.String(128))
    email = db.Column(db.String(128))
    category = db.Column(db.String(256))
    searched_string = db.Column(db.String(128))
    searched_start = db.Column(db.String(128))
    searched_end = db.Column(db.String(128))
    found_string = db.Column(db.String(128))
    found_start = db.Column(db.String(128))
    found_end = db.Column(db.String(128))
    feedback = db.Column(db.String(512))
    json = db.Column(db.String())
    start_coord = db.Column(db.String())
    end_coord = db.Column(db.String())
    report = db.Column(db.String(256))
    solved = db.Column(db.Boolean, default=False)


class Errors(db.Model):
    __tablename__ = "runtime_errors"
    __bind_key__ = "collected_data"

    id = db.Column(db.Integer(), primary_key=True)
    version = db.Column(db.String(16))
    datetime = db.Column(db.DateTime)
    error_type = db.Column(db.String(256))
    error_message = db.Column(db.String(256))
    url = db.Column(db.String(256))
    method = db.Column(db.String(256))
    browser = db.Column(db.String(256))
    pickle = db.Column(db.String(256))
    report = db.Column(db.String(256))
    solved = db.Column(db.Boolean, default=False)


#####
# TABLELLE PER MAREA
# {"ordine": "1",
# "ID_stazione": "01025",
# "stazione": "Punta Salute Canal Grande",
# "nome_abbr": "PSalute",
# "latDMSN": "452551.88",
# "lonDMSE": "122010.96",
# "latDDN": "45.431078",
# "lonDDE": "12.336378",
# "data": "2022-06-28 15:15:00",
# "valore": "0.34 m"}
#####

class Tide(db.Model):
    __tablename__ = "tide"

    id = db.Column(db.Integer(), primary_key=True)
    id_station = db.Column(db.String(8))
    station = db.Column(db.String(64))
    short_name = db.Column(db.String(16))
    latDMSN = db.Column(db.Float)
    lonDMSE = db.Column(db.Float)
    latDDN = db.Column(db.Float)
    lonDDE = db.Column(db.Float)
    updated_at = db.Column(db.DateTime)
    uploaded_at = db.Column(db.DateTime)
    value = db.Column(db.Float)

    def get_dict(self):
        return {
            "id_station": self.id_station,
            "station": self.station,
            "short_name": self.short_name,
            "latDMSN": self.latDMSN,
            "lonDMSE": self.lonDMSE,
            "latDDN": self.latDDN,
            "lonDDE": self.lonDDE,
            "updated_at": self.updated_at,
            "uploaded_at": self.uploaded_at,
            "value": self.value,
            "tide_level": int(100*self.value)
        }
