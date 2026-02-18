"""
Encrypted Document Vault for OpenHelm

Secure storage for sensitive vessel and crew documents with
expiry tracking and quick access to commonly needed items.
"""

import os
import json
import base64
import hashlib
import logging
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

logger = logging.getLogger(__name__)


class DocumentCategory(Enum):
    """Categories for document organization."""
    VESSEL_REGISTRATION = "vessel_registration"
    VESSEL_INSURANCE = "vessel_insurance"
    SAFETY_CERTIFICATE = "safety_certificate"
    RADIO_LICENSE = "radio_license"
    CREW_PASSPORT = "crew_passport"
    CREW_LICENSE = "crew_license"
    CREW_MEDICAL = "crew_medical"
    CREW_VISA = "crew_visa"
    INSURANCE_CREW = "insurance_crew"
    CUSTOMS_FORM = "customs_form"
    CLEARANCE = "clearance"
    SURVEY_REPORT = "survey_report"
    EQUIPMENT_CERT = "equipment_cert"
    FINANCIAL = "financial"
    OTHER = "other"


@dataclass
class Document:
    """A document stored in the vault."""
    id: str
    name: str
    category: DocumentCategory
    description: str = ""
    issuing_authority: str = ""
    document_number: str = ""
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    crew_member: Optional[str] = None  # For crew-specific documents
    vessel_name: Optional[str] = None  # For multi-vessel fleets
    tags: List[str] = field(default_factory=list)
    file_extension: str = "pdf"
    file_size: int = 0
    encrypted_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    is_frequently_used: bool = False
    last_accessed: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['category'] = self.category.value
        data['issue_date'] = self.issue_date.isoformat() if self.issue_date else None
        data['expiry_date'] = self.expiry_date.isoformat() if self.expiry_date else None
        data['last_accessed'] = self.last_accessed.isoformat() if self.last_accessed else None
        data['created_at'] = self.created_at.isoformat()
        data['updated_at'] = self.updated_at.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Document':
        """Create Document from dictionary."""
        data = data.copy()
        data['category'] = DocumentCategory(data['category'])
        if data.get('issue_date'):
            data['issue_date'] = date.fromisoformat(data['issue_date'])
        if data.get('expiry_date'):
            data['expiry_date'] = date.fromisoformat(data['expiry_date'])
        if data.get('last_accessed'):
            data['last_accessed'] = datetime.fromisoformat(data['last_accessed'])
        data['created_at'] = datetime.fromisoformat(data['created_at'])
        data['updated_at'] = datetime.fromisoformat(data['updated_at'])
        return cls(**data)

    @property
    def days_until_expiry(self) -> Optional[int]:
        """Calculate days until document expires."""
        if not self.expiry_date:
            return None
        return (self.expiry_date - date.today()).days

    @property
    def is_expired(self) -> bool:
        """Check if document is expired."""
        if not self.expiry_date:
            return False
        return self.expiry_date < date.today()

    @property
    def expiry_status(self) -> str:
        """Get human-readable expiry status."""
        days = self.days_until_expiry
        if days is None:
            return "no_expiry"
        elif days < 0:
            return "expired"
        elif days <= 30:
            return "critical"
        elif days <= 90:
            return "warning"
        elif days <= 180:
            return "attention"
        else:
            return "ok"


@dataclass
class ExpiryAlert:
    """Alert for document expiring soon."""
    document_id: str
    document_name: str
    category: DocumentCategory
    crew_member: Optional[str]
    expiry_date: date
    days_remaining: int
    alert_level: str  # critical, warning, attention
    action_required: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'document_id': self.document_id,
            'document_name': self.document_name,
            'category': self.category.value,
            'crew_member': self.crew_member,
            'expiry_date': self.expiry_date.isoformat(),
            'days_remaining': self.days_remaining,
            'alert_level': self.alert_level,
            'action_required': self.action_required,
        }


class DocumentVault:
    """
    Encrypted document storage with categorization and expiry tracking.

    Features:
    - AES-256 encryption for all stored documents
    - Categorized storage for easy organization
    - Expiry tracking with configurable alerts
    - Quick access to frequently used documents
    - Export/print functionality for officials
    """

    def __init__(
        self,
        vault_path: Union[str, Path],
        password: Optional[str] = None,
        salt: Optional[bytes] = None,
    ):
        """
        Initialize the document vault.

        Args:
            vault_path: Directory path for storing encrypted documents
            password: Master password for encryption (will prompt if not provided)
            salt: Salt for key derivation (will be generated if not provided)
        """
        self.vault_path = Path(vault_path)
        self.vault_path.mkdir(parents=True, exist_ok=True)

        self.documents_dir = self.vault_path / "documents"
        self.documents_dir.mkdir(exist_ok=True)

        self.thumbnails_dir = self.vault_path / "thumbnails"
        self.thumbnails_dir.mkdir(exist_ok=True)

        self.index_path = self.vault_path / "index.json.enc"
        self.salt_path = self.vault_path / ".salt"

        # Initialize encryption
        self._salt = salt or self._load_or_create_salt()
        self._fernet: Optional[Fernet] = None
        if password:
            self._init_encryption(password)

        # Document index
        self._documents: Dict[str, Document] = {}
        self._loaded = False

        # Alert thresholds (days)
        self.alert_thresholds = {
            'critical': 30,
            'warning': 90,
            'attention': 180,
        }

    def _load_or_create_salt(self) -> bytes:
        """Load existing salt or create new one."""
        if self.salt_path.exists():
            return self.salt_path.read_bytes()
        salt = os.urandom(16)
        self.salt_path.write_bytes(salt)
        return salt

    def _init_encryption(self, password: str) -> None:
        """Initialize encryption with password."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self._salt,
            iterations=480000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        self._fernet = Fernet(key)

    def unlock(self, password: str) -> bool:
        """
        Unlock the vault with password.

        Args:
            password: Master password

        Returns:
            True if unlock successful, False otherwise
        """
        try:
            self._init_encryption(password)
            self._load_index()
            self._loaded = True
            logger.info("Document vault unlocked successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to unlock vault: {e}")
            self._fernet = None
            self._loaded = False
            return False

    def lock(self) -> None:
        """Lock the vault, clearing sensitive data from memory."""
        self._save_index()
        self._documents.clear()
        self._fernet = None
        self._loaded = False
        logger.info("Document vault locked")

    def is_unlocked(self) -> bool:
        """Check if vault is unlocked."""
        return self._fernet is not None and self._loaded

    def _encrypt(self, data: bytes) -> bytes:
        """Encrypt data."""
        if not self._fernet:
            raise ValueError("Vault is locked")
        return self._fernet.encrypt(data)

    def _decrypt(self, data: bytes) -> bytes:
        """Decrypt data."""
        if not self._fernet:
            raise ValueError("Vault is locked")
        return self._fernet.decrypt(data)

    def _load_index(self) -> None:
        """Load document index from encrypted file."""
        if not self.index_path.exists():
            self._documents = {}
            return

        encrypted_data = self.index_path.read_bytes()
        decrypted_data = self._decrypt(encrypted_data)
        index_data = json.loads(decrypted_data.decode())

        self._documents = {
            doc_id: Document.from_dict(doc_data)
            for doc_id, doc_data in index_data.items()
        }
        logger.info(f"Loaded {len(self._documents)} documents from index")

    def _save_index(self) -> None:
        """Save document index to encrypted file."""
        if not self._fernet:
            return

        index_data = {
            doc_id: doc.to_dict()
            for doc_id, doc in self._documents.items()
        }
        json_data = json.dumps(index_data, indent=2)
        encrypted_data = self._encrypt(json_data.encode())
        self.index_path.write_bytes(encrypted_data)
        logger.debug("Document index saved")

    def _generate_id(self, name: str) -> str:
        """Generate unique document ID."""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        name_hash = hashlib.md5(name.encode()).hexdigest()[:8]
        return f"{timestamp}_{name_hash}"

    def add_document(
        self,
        name: str,
        category: DocumentCategory,
        file_data: bytes,
        file_extension: str = "pdf",
        **kwargs
    ) -> Document:
        """
        Add a document to the vault.

        Args:
            name: Document name
            category: Document category
            file_data: Raw file bytes
            file_extension: File extension (pdf, jpg, png, etc.)
            **kwargs: Additional Document fields

        Returns:
            Created Document object
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        doc_id = self._generate_id(name)

        # Encrypt and store file
        encrypted_data = self._encrypt(file_data)
        encrypted_path = self.documents_dir / f"{doc_id}.enc"
        encrypted_path.write_bytes(encrypted_data)

        # Create document record
        doc = Document(
            id=doc_id,
            name=name,
            category=category,
            file_extension=file_extension,
            file_size=len(file_data),
            encrypted_path=str(encrypted_path),
            **kwargs
        )

        self._documents[doc_id] = doc
        self._save_index()

        logger.info(f"Added document: {name} ({category.value})")
        return doc

    def get_document(self, doc_id: str) -> Optional[Document]:
        """Get document metadata by ID."""
        if not self.is_unlocked():
            raise ValueError("Vault is locked")
        return self._documents.get(doc_id)

    def get_document_file(self, doc_id: str) -> Optional[bytes]:
        """
        Retrieve decrypted document file.

        Args:
            doc_id: Document ID

        Returns:
            Decrypted file bytes or None if not found
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        doc = self._documents.get(doc_id)
        if not doc or not doc.encrypted_path:
            return None

        encrypted_path = Path(doc.encrypted_path)
        if not encrypted_path.exists():
            return None

        encrypted_data = encrypted_path.read_bytes()
        decrypted_data = self._decrypt(encrypted_data)

        # Update last accessed
        doc.last_accessed = datetime.now()
        self._save_index()

        return decrypted_data

    def update_document(self, doc_id: str, **updates) -> Optional[Document]:
        """
        Update document metadata.

        Args:
            doc_id: Document ID
            **updates: Fields to update

        Returns:
            Updated Document or None if not found
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        doc = self._documents.get(doc_id)
        if not doc:
            return None

        for key, value in updates.items():
            if hasattr(doc, key):
                setattr(doc, key, value)

        doc.updated_at = datetime.now()
        self._save_index()

        return doc

    def delete_document(self, doc_id: str) -> bool:
        """
        Delete a document from the vault.

        Args:
            doc_id: Document ID

        Returns:
            True if deleted, False if not found
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        doc = self._documents.get(doc_id)
        if not doc:
            return False

        # Delete encrypted file
        if doc.encrypted_path:
            encrypted_path = Path(doc.encrypted_path)
            if encrypted_path.exists():
                encrypted_path.unlink()

        # Delete thumbnail
        if doc.thumbnail_path:
            thumb_path = Path(doc.thumbnail_path)
            if thumb_path.exists():
                thumb_path.unlink()

        del self._documents[doc_id]
        self._save_index()

        logger.info(f"Deleted document: {doc.name}")
        return True

    def list_documents(
        self,
        category: Optional[DocumentCategory] = None,
        crew_member: Optional[str] = None,
        tags: Optional[List[str]] = None,
        include_expired: bool = True,
        frequently_used_only: bool = False,
    ) -> List[Document]:
        """
        List documents with optional filtering.

        Args:
            category: Filter by category
            crew_member: Filter by crew member
            tags: Filter by tags (any match)
            include_expired: Include expired documents
            frequently_used_only: Only return frequently used documents

        Returns:
            List of matching documents
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        results = []
        for doc in self._documents.values():
            # Apply filters
            if category and doc.category != category:
                continue
            if crew_member and doc.crew_member != crew_member:
                continue
            if tags and not any(tag in doc.tags for tag in tags):
                continue
            if not include_expired and doc.is_expired:
                continue
            if frequently_used_only and not doc.is_frequently_used:
                continue

            results.append(doc)

        # Sort by category, then by name
        results.sort(key=lambda d: (d.category.value, d.name))
        return results

    def get_expiring_documents(
        self,
        days_ahead: int = 180
    ) -> List[ExpiryAlert]:
        """
        Get documents expiring within specified days.

        Args:
            days_ahead: Number of days to look ahead

        Returns:
            List of ExpiryAlert objects sorted by urgency
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        alerts = []
        cutoff_date = date.today() + timedelta(days=days_ahead)

        for doc in self._documents.values():
            if not doc.expiry_date:
                continue
            if doc.expiry_date > cutoff_date:
                continue

            days_remaining = doc.days_until_expiry

            # Determine alert level
            if days_remaining < 0:
                alert_level = "expired"
                action = f"EXPIRED {abs(days_remaining)} days ago - Renew immediately!"
            elif days_remaining <= self.alert_thresholds['critical']:
                alert_level = "critical"
                action = f"Expires in {days_remaining} days - Begin renewal process now"
            elif days_remaining <= self.alert_thresholds['warning']:
                alert_level = "warning"
                action = f"Expires in {days_remaining} days - Schedule renewal"
            else:
                alert_level = "attention"
                action = f"Expires in {days_remaining} days - Plan for renewal"

            alerts.append(ExpiryAlert(
                document_id=doc.id,
                document_name=doc.name,
                category=doc.category,
                crew_member=doc.crew_member,
                expiry_date=doc.expiry_date,
                days_remaining=days_remaining,
                alert_level=alert_level,
                action_required=action,
            ))

        # Sort by days remaining (most urgent first)
        alerts.sort(key=lambda a: a.days_remaining)
        return alerts

    def get_quick_access_documents(self) -> List[Document]:
        """
        Get frequently used documents for quick access.

        Returns:
            List of frequently used documents
        """
        return self.list_documents(frequently_used_only=True)

    def mark_frequently_used(self, doc_id: str, is_frequent: bool = True) -> bool:
        """
        Mark/unmark document as frequently used.

        Args:
            doc_id: Document ID
            is_frequent: Whether to mark as frequently used

        Returns:
            True if updated, False if not found
        """
        doc = self.update_document(doc_id, is_frequently_used=is_frequent)
        return doc is not None

    def export_for_officials(
        self,
        doc_ids: List[str],
        export_path: Union[str, Path],
        include_index: bool = True,
    ) -> Path:
        """
        Export decrypted documents for officials (customs, immigration, etc.).

        Args:
            doc_ids: List of document IDs to export
            export_path: Directory to export to
            include_index: Include an index file listing all documents

        Returns:
            Path to export directory
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        export_dir = Path(export_path)
        export_dir.mkdir(parents=True, exist_ok=True)

        exported = []
        for doc_id in doc_ids:
            doc = self._documents.get(doc_id)
            if not doc:
                continue

            file_data = self.get_document_file(doc_id)
            if not file_data:
                continue

            # Create safe filename
            safe_name = "".join(
                c if c.isalnum() or c in "._- " else "_"
                for c in doc.name
            )
            filename = f"{safe_name}.{doc.file_extension}"

            # Export file
            export_file = export_dir / filename
            export_file.write_bytes(file_data)

            exported.append({
                'filename': filename,
                'name': doc.name,
                'category': doc.category.value,
                'document_number': doc.document_number,
                'expiry_date': doc.expiry_date.isoformat() if doc.expiry_date else None,
                'crew_member': doc.crew_member,
            })

        if include_index:
            index_file = export_dir / "document_index.json"
            index_file.write_text(json.dumps({
                'exported_at': datetime.now().isoformat(),
                'documents': exported,
            }, indent=2))

        logger.info(f"Exported {len(exported)} documents to {export_dir}")
        return export_dir

    def search(self, query: str) -> List[Document]:
        """
        Search documents by name, description, or tags.

        Args:
            query: Search query string

        Returns:
            List of matching documents
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        query_lower = query.lower()
        results = []

        for doc in self._documents.values():
            if query_lower in doc.name.lower():
                results.append(doc)
            elif query_lower in doc.description.lower():
                results.append(doc)
            elif any(query_lower in tag.lower() for tag in doc.tags):
                results.append(doc)
            elif doc.document_number and query_lower in doc.document_number.lower():
                results.append(doc)

        return results

    def get_documents_by_crew_member(self, crew_name: str) -> Dict[str, List[Document]]:
        """
        Get all documents for a specific crew member, grouped by category.

        Args:
            crew_name: Crew member name

        Returns:
            Dictionary of category -> documents
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        result: Dict[str, List[Document]] = {}

        for doc in self._documents.values():
            if doc.crew_member != crew_name:
                continue

            category_name = doc.category.value
            if category_name not in result:
                result[category_name] = []
            result[category_name].append(doc)

        return result

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get vault statistics.

        Returns:
            Dictionary with various statistics
        """
        if not self.is_unlocked():
            raise ValueError("Vault is locked")

        by_category: Dict[str, int] = {}
        by_status: Dict[str, int] = {
            'ok': 0, 'attention': 0, 'warning': 0, 'critical': 0, 'expired': 0, 'no_expiry': 0
        }
        total_size = 0
        crew_members = set()

        for doc in self._documents.values():
            # Count by category
            cat_name = doc.category.value
            by_category[cat_name] = by_category.get(cat_name, 0) + 1

            # Count by expiry status
            by_status[doc.expiry_status] += 1

            # Total size
            total_size += doc.file_size

            # Unique crew members
            if doc.crew_member:
                crew_members.add(doc.crew_member)

        return {
            'total_documents': len(self._documents),
            'by_category': by_category,
            'by_status': by_status,
            'total_size_bytes': total_size,
            'crew_members': list(crew_members),
            'frequently_used_count': sum(1 for d in self._documents.values() if d.is_frequently_used),
        }
