from apps.bom.models.best_estimate_models import BestEstimateStatus
from apps.bom.repositories.best_estimate_repository import BestEstimateRepository


class BestEstimatePermission:
    """
    Flow status:
        DRAFT   -> AM bisa input Est Month, AM bisa submit (kirim ke Review) jika semua terisi
        REVIEW  -> RM bisa edit Est Month dan mengubah ke Selesai; AM hanya view
        SELESAI -> Semua hanya view
    """

    @staticmethod
    def can_access_module(user):
        if not getattr(user, "is_authenticated", False):
            return False

        if user.is_superuser:
            return True

        # Check assignment-based role using title_id
        assignment = BestEstimateRepository.get_user_assignment(user)
        
        if assignment is None:
            print(f"DEBUG: No assignment found for user {user.username}")
            return False
        
        print(f"DEBUG: Assignment for user {user.username}: title_id={assignment.title_id}, employee={assignment.employee}, employee_id={assignment.employee_id if hasattr(assignment, 'employee_id') else 'N/A'}")
        
        # Role detection based on title_id:
        # AM: title_id == 2 (Area Manager)
        # RM: title_id == 3 (Regional Manager)
        # HO: site_id == 1 (Head Office)
        if assignment.title_id == BestEstimateRepository.AM_TITLE_ID:
            print(f"DEBUG: User {user.username} is AM (title_id=2)")
            return True
        if assignment.title_id == BestEstimateRepository.RM_TITLE_ID:
            print(f"DEBUG: User {user.username} is RM (title_id=3)")
            return True
        if BestEstimateRepository.is_ho_assignment(assignment):
            print(f"DEBUG: User {user.username} is HO (site_id=1)")
            return True
        
        print(f"DEBUG: User {user.username} has no valid role (title_id={assignment.title_id})")
        return False

    @staticmethod
    def get_scoped_queryset(user):
        try:
            return BestEstimateRepository.get_scoped_headers(user)
        except Exception as e:
            print(f"Error getting scoped queryset for user {user}: {e}")
            return BestEstimateRepository.get_header_queryset().none()

    @classmethod
    def can_view_header(cls, user, header):
        if header is None or not cls.can_access_module(user):
            return False
        return cls.get_scoped_queryset(user).filter(pk=header.pk).exists()

    @classmethod
    def can_create(cls, user):
        """Hanya AM yang bisa membuat Best Estimate baru."""
        if user.is_superuser:
            return True
        
        # Check assignment-based role using title_id
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment and assignment.title_id == BestEstimateRepository.AM_TITLE_ID:
            return True
        
        return False

    @classmethod
    def can_edit(cls, user):
        """
        AM bisa edit saat Draft, RM bisa edit saat Review.
        """
        if user.is_superuser:
            return True

        # Check assignment-based role using title_id
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None:
            print(f"DEBUG can_edit: user={user.username} - no assignment")
            return False
        
        result = assignment.title_id == BestEstimateRepository.AM_TITLE_ID or assignment.title_id == BestEstimateRepository.RM_TITLE_ID
        print(f"DEBUG can_edit: user={user.username}, title_id={assignment.title_id}, result={result}")
        return result

    @classmethod
    def can_edit_header(cls, user, header):
        """
        AM: bisa edit saat status DRAFT dan header miliknya sendiri saja.
        RM: bisa edit saat status REVIEW dan header dalam scope-nya (AM di bawahnya).
        """
        if header is None:
            return False

        if user.is_superuser:
            return True

        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None:
            return False

        print(f"DEBUG can_edit_header: user={user.username}, title_id={assignment.title_id}")
        print(f"DEBUG can_edit_header: header.status={header.status}, header.am_id={header.am_id}")
        if assignment.employee:
            print(f"DEBUG can_edit_header: assignment.employee.id={assignment.employee.id}")

        # AM: boleh edit saat DRAFT saja dan HANYA header miliknya sendiri
        if assignment.title_id == BestEstimateRepository.AM_TITLE_ID:
            if header.status != BestEstimateStatus.DRAFT:
                print(f"DEBUG can_edit_header: AM cannot edit - status is not DRAFT")
                return False
            # Strict check: header harus milik AM ini berdasarkan employee_id
            if assignment.employee:
                employee_id = getattr(assignment, 'employee_id', None) or getattr(assignment.employee, 'id', None)
                print(f"DEBUG can_edit_header: Checking employee_id={employee_id} vs header.am_id={header.am_id}")
                if employee_id and header.am_id == employee_id:
                    print(f"DEBUG can_edit_header: AM CAN edit - header belongs to this AM")
                    return True
            # AM tidak bisa edit header milik AM lain, tidak ada fallback
            print(f"DEBUG can_edit_header: AM cannot edit - header does not belong to this AM")
            return False

        # RM: boleh edit saat REVIEW saja untuk semua AM di bawahnya
        if assignment.title_id == BestEstimateRepository.RM_TITLE_ID:
            if header.status != BestEstimateStatus.REVIEW:
                return False
            return cls.get_scoped_queryset(user).filter(pk=header.pk).exists()

        return False

    @classmethod
    def can_submit_header(cls, user, header):
        """
        AM dapat mengirim ke Review hanya saat status DRAFT dan semua Est Month terisi.
        AM hanya bisa submit header miliknya sendiri.
        Validasi data (semua bulan terisi) dilakukan di service.
        """
        if header is None:
            return False

        if user.is_superuser:
            return True

        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None or assignment.title_id != BestEstimateRepository.AM_TITLE_ID:
            return False

        if header.status != BestEstimateStatus.DRAFT:
            return False

        if assignment.employee is None:
            return False

        # Strict check: header harus milik AM ini berdasarkan employee_id
        if assignment.employee:
            employee_id = getattr(assignment, 'employee_id', None) or getattr(assignment.employee, 'id', None)
            if employee_id and header.am_id == employee_id:
                return True
        
        # AM tidak bisa submit header milik AM lain
        return False

    @classmethod
    def can_approve_header(cls, user, header):
        """
        RM dapat menyelesaikan (Selesai) saat status REVIEW dan dalam region-nya.
        """
        if header is None:
            return False

        if user.is_superuser:
            return True

        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None or assignment.title_id != BestEstimateRepository.RM_TITLE_ID:
            return False

        if header.status != BestEstimateStatus.REVIEW:
            return False

        return cls.get_scoped_queryset(user).filter(pk=header.pk).exists()

    @classmethod
    def can_reject_header(cls, user, header):
        """
        RM dapat reject (kembalikan ke DRAFT) saat status REVIEW dan dalam region-nya.
        """
        if header is None:
            return False

        if user.is_superuser:
            return True

        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None or assignment.title_id != BestEstimateRepository.RM_TITLE_ID:
            return False

        if header.status != BestEstimateStatus.REVIEW:
            return False

        return cls.get_scoped_queryset(user).filter(pk=header.pk).exists()

    @staticmethod
    def can_submit(user):
        """Apakah user berperan sebagai AM (yang bisa submit)."""
        if user.is_superuser:
            return True
        
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment and assignment.title_id == BestEstimateRepository.AM_TITLE_ID:
            return True
        
        return False

    @staticmethod
    def can_approve(user):
        """Apakah user berperan sebagai RM atau HO (yang bisa approve/selesai)."""
        if user.is_superuser:
            return True
        
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None:
            return False
        
        if assignment.title_id == BestEstimateRepository.RM_TITLE_ID:
            return True
        if BestEstimateRepository.is_ho_assignment(assignment):
            return True
        
        return False

    @staticmethod
    def can_reject(user):
        """Apakah user berperan sebagai RM (yang bisa reject)."""
        if user.is_superuser:
            return True
        
        assignment = BestEstimateRepository.get_user_assignment(user)
        result = assignment and assignment.title_id == BestEstimateRepository.RM_TITLE_ID
        print(f"DEBUG can_reject: user={user.username}, title_id={assignment.title_id if assignment else 'N/A'}, result={result}")
        return result

    @classmethod
    def get_user_role(cls, user):
        """Mengembalikan role string: 'am', 'rm', 'ho', atau None."""
        if user.is_superuser:
            return "ho"
        
        # Check assignment-based role using title_id
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None:
            return None
        
        if assignment.title_id == BestEstimateRepository.AM_TITLE_ID:
            return "am"
        if assignment.title_id == BestEstimateRepository.RM_TITLE_ID:
            return "rm"
        if BestEstimateRepository.is_ho_assignment(assignment):
            return "ho"
        
        return None